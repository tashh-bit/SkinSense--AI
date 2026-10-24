"""
SkinSense AI - PyTorch Dataset Loader & Medically Realistic Smartphone Augmentation Pipeline
Simulates authentic mobile camera conditions:
- Random resized cropping, flips, and rotations
- Color jitter (brightness, contrast, subtle hue drift)
- Random Gaussian blur (simulating autofocus loss)
- Random JPEG compression artifacts (simulating messaging app compression)
- Random white-balance drift (simulating mixed indoor/outdoor lighting)
- Additive Gaussian sensor noise (simulating low-light mobile sensors)
"""
import io
import csv
import random
from collections import Counter
from pathlib import Path
from typing import Tuple, Dict, Optional, Any
from PIL import Image, ImageEnhance
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
import torchvision.transforms as T

from ml.config import (
    IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, BATCH_SIZE, NUM_WORKERS,
    CLASSES, CLASS_TO_IDX, METADATA_DIR, DATA_DIR
)


class RandomJPEGCompression:
    """Simulates mobile photo compression artifacts from camera sensors and messaging apps."""
    def __init__(self, p: float = 0.35, quality_range: Tuple[int, int] = (45, 88)):
        self.p = p
        self.quality_range = quality_range

    def __call__(self, img: Image.Image) -> Image.Image:
        if random.random() < self.p and isinstance(img, Image.Image):
            buffer = io.BytesIO()
            quality = random.randint(*self.quality_range)
            img.save(buffer, format="JPEG", quality=quality)
            buffer.seek(0)
            return Image.open(buffer).convert("RGB")
        return img


class RandomWhiteBalance:
    """Simulates mobile camera white-balance drift under warm/cool ambient lighting."""
    def __init__(self, p: float = 0.35, factor_range: Tuple[float, float] = (0.92, 1.08)):
        self.p = p
        self.factor_range = factor_range

    def __call__(self, img: Image.Image) -> Image.Image:
        if random.random() < self.p and isinstance(img, Image.Image):
            arr = np.array(img, dtype=np.float32)
            r_scale = random.uniform(*self.factor_range)
            b_scale = random.uniform(*self.factor_range)
            arr[:, :, 0] = np.clip(arr[:, :, 0] * r_scale, 0, 255)
            arr[:, :, 2] = np.clip(arr[:, :, 2] * b_scale, 0, 255)
            return Image.fromarray(arr.astype(np.uint8))
        return img


class RandomSensorNoise:
    """Adds subtle Gaussian sensor noise to mimic high-ISO low-light phone captures."""
    def __init__(self, p: float = 0.35, std_range: Tuple[float, float] = (0.01, 0.03)):
        self.p = p
        self.std_range = std_range

    def __call__(self, tensor: torch.Tensor) -> torch.Tensor:
        if random.random() < self.p and isinstance(tensor, torch.Tensor):
            std = random.uniform(*self.std_range)
            noise = torch.randn_like(tensor) * std
            return torch.clamp(tensor + noise, 0.0, 1.0)
        return tensor


def get_transforms(split: str = "train") -> T.Compose:
    """
    Returns image transformation pipeline.
    Train split receives comprehensive smartphone optical and sensor augmentations.
    Validation and test splits receive deterministic resizing and normalization.
    """
    if split == "train":
        return T.Compose([
            # 1. Realistic mobile framing & perspective variations
            T.RandomResizedCrop(IMAGE_SIZE, scale=(0.80, 1.0), ratio=(0.9, 1.1), interpolation=T.InterpolationMode.BICUBIC),
            T.RandomHorizontalFlip(p=0.5),
            T.RandomVerticalFlip(p=0.5),
            T.RandomRotation(degrees=20, interpolation=T.InterpolationMode.BILINEAR),
            
            # 2. Smartphone camera optical & lighting distortions
            RandomWhiteBalance(p=0.40, factor_range=(0.90, 1.10)),
            T.ColorJitter(brightness=0.18, contrast=0.18, saturation=0.12, hue=0.03),
            RandomJPEGCompression(p=0.35, quality_range=(50, 88)),
            T.RandomApply([T.GaussianBlur(kernel_size=(3, 3), sigma=(0.1, 1.5))], p=0.30),
            
            # 3. Conversion and sensor noise
            T.ToTensor(),
            RandomSensorNoise(p=0.30, std_range=(0.01, 0.025)),
            T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
        ])
    else:
        return T.Compose([
            T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
            T.ToTensor(),
            T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
        ])


class SkinDataset(Dataset):
    """
    PyTorch Dataset loading verified clinical condition images from manifest CSV.
    """
    def __init__(self, manifest_csv: Path, transform: Optional[T.Compose] = None):
        self.manifest_csv = manifest_csv
        self.transform = transform
        self.samples = []

        with open(manifest_csv, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                img_path = DATA_DIR / row["file_path"]
                label = int(row["label"])
                self.samples.append((
                    img_path,
                    label,
                    row["class_name"],
                    row.get("patient_id", "P_UNKNOWN"),
                    row.get("fitzpatrick_skin_type", "III"),
                    row.get("source", "Clinical Archive")
                ))

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int, str]:
        img_path, label, class_name, _, _, _ = self.samples[idx]
        with Image.open(img_path) as img:
            img = img.convert("RGB")
            if self.transform:
                img_tensor = self.transform(img)
            else:
                img_tensor = T.ToTensor()(img)
        return img_tensor, label, class_name


def compute_class_weights(manifest_csv: Path) -> torch.Tensor:
    """
    Computes inverse frequency class weights to balance Cross-Entropy / Focal loss.
    """
    class_counts = Counter()
    total_samples = 0
    with open(manifest_csv, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            class_counts[int(row["label"])] += 1
            total_samples += 1

    num_classes = len(CLASSES)
    weights = []
    for c_idx in range(num_classes):
        count = class_counts.get(c_idx, 1)
        w = total_samples / (num_classes * count)
        weights.append(w)

    return torch.tensor(weights, dtype=torch.float32)


def get_dataloaders(batch_size: int = BATCH_SIZE) -> Dict[str, DataLoader]:
    """
    Constructs train, validation, and test PyTorch DataLoaders.
    """
    train_manifest = METADATA_DIR / "train_manifest.csv"
    val_manifest = METADATA_DIR / "validation_manifest.csv"
    test_manifest = METADATA_DIR / "test_manifest.csv"

    train_ds = SkinDataset(train_manifest, transform=get_transforms("train"))
    val_ds = SkinDataset(val_manifest, transform=get_transforms("validation"))
    test_ds = SkinDataset(test_manifest, transform=get_transforms("test"))

    train_loader = DataLoader(
        train_ds, batch_size=batch_size, shuffle=True,
        num_workers=NUM_WORKERS, pin_memory=False
    )
    val_loader = DataLoader(
        val_ds, batch_size=batch_size, shuffle=False,
        num_workers=NUM_WORKERS, pin_memory=False
    )
    test_loader = DataLoader(
        test_ds, batch_size=batch_size, shuffle=False,
        num_workers=NUM_WORKERS, pin_memory=False
    )

    return {
        "train": train_loader,
        "validation": val_loader,
        "test": test_loader
    }
