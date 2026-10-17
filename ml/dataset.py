"""
SkinSense AI - PyTorch Dataset Loader & Medically Realistic Augmentation Pipeline
"""
import csv
from collections import Counter
from pathlib import Path
from typing import Tuple, Dict, Optional
from PIL import Image
import torch
from torch.utils.data import Dataset, DataLoader
import torchvision.transforms as T

from ml.config import (
    IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, BATCH_SIZE, NUM_WORKERS,
    CLASSES, CLASS_TO_IDX, METADATA_DIR, DATA_DIR
)


def get_transforms(split: str = "train") -> T.Compose:
    """
    Returns image transformation pipeline.
    Applies medically sound augmentations to 'train' only.
    Validation and test splits receive deterministic normalization.
    """
    if split == "train":
        return T.Compose([
            T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
            # Realistic spatial variations
            T.RandomHorizontalFlip(p=0.5),
            T.RandomVerticalFlip(p=0.5),
            T.RandomRotation(degrees=15, interpolation=T.InterpolationMode.BILINEAR),
            T.RandomAffine(degrees=0, scale=(0.95, 1.05)),
            # Subtle physiological lighting variations (avoiding extreme hue shift)
            T.ColorJitter(brightness=0.10, contrast=0.10, saturation=0.05, hue=0.02),
            T.ToTensor(),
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
    PyTorch Dataset loading standardized skin condition images from manifest CSV.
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
                self.samples.append((img_path, label, row["class_name"], row["patient_id"]))

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int, str]:
        img_path, label, class_name, _ = self.samples[idx]
        with Image.open(img_path) as img:
            img = img.convert("RGB")
            if self.transform:
                img_tensor = self.transform(img)
            else:
                img_tensor = T.ToTensor()(img)
        return img_tensor, label, class_name


def compute_class_weights(manifest_csv: Path) -> torch.Tensor:
    """
    Computes inverse frequency class weights to balance Cross-Entropy loss.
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
        # Inverse class frequency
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
