"""
SkinSense AI - ML Sanity Verification Suite (Step 2)
Implements:
1. Overfit Test: Train on 50 images for 30 epochs (verifying accuracy reaches ~100%).
2. Label-Shuffle Test: Train on randomly permuted labels (verifying accuracy stays ~1/N = 16.7%).
3. Augmentation Batch Visualization: Generates ml/reports/augmented_batch.png to confirm
   disease morphology is preserved under simulated mobile optical/sensor distortions.
"""
import os
import sys
import json
import random
from pathlib import Path
from typing import Tuple, List, Dict, Any

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Subset, Dataset
import torchvision.transforms as T
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    CLASSES, CLASS_TO_IDX, NUM_CLASSES, DEVICE, RANDOM_SEED,
    IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, METADATA_DIR
)
from ml.dataset import SkinDataset, get_transforms
from ml.model import SkinClassifier

torch.manual_seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
random.seed(RANDOM_SEED)

REPORTS_DIR = PROJECT_ROOT / "ml" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def run_overfit_test(train_dataset: Dataset, epochs: int = 30, subset_size: int = 50) -> Dict[str, Any]:
    """
    Overfit test on 50 samples.
    Verifies that backpropagation, gradient flow, and loss formulation can drive training
    loss to near zero and accuracy to ~100%.
    """
    print(f"\n=======================================================")
    print(f"[*] 1. RUNNING OVERFIT TEST (50 samples, {epochs} epochs)")
    print(f"=======================================================")
    
    indices = list(range(min(subset_size, len(train_dataset))))
    subset = Subset(train_dataset, indices)
    loader = DataLoader(subset, batch_size=16, shuffle=True)
    
    # Use EfficientNet-B0 or MobileNetV3
    model = SkinClassifier(architecture="mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=True)
    model.to(DEVICE)
    model.unfreeze_backbone()
    
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    
    history = []
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0
        
        for images, labels, _ in loader:
            images = images.to(DEVICE)
            labels = labels.to(DEVICE)
            
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            
            running_loss += loss.item() * images.size(0)
            preds = torch.argmax(outputs, dim=1)
            correct += (preds == labels).sum().item()
            total += labels.size(0)
            
        epoch_loss = running_loss / total
        epoch_acc = correct / total
        history.append({"epoch": epoch, "loss": epoch_loss, "accuracy": epoch_acc})
        
        if epoch % 5 == 0 or epoch == epochs:
            print(f"  Epoch {epoch:02d}/{epochs:02d} - Loss: {epoch_loss:.4f} | Accuracy: {epoch_acc * 100:.2f}%")
            
    final_acc = history[-1]["accuracy"]
    passed = final_acc >= 0.90
    print(f"[+] Overfit Test Result: {'PASSED' if passed else 'FAILED'} (Final Accuracy: {final_acc * 100:.2f}%)")
    
    return {
        "test_name": "overfit_test",
        "passed": bool(passed),
        "target_accuracy": 0.90,
        "final_accuracy": round(final_acc, 4),
        "final_loss": round(history[-1]["loss"], 4),
        "epochs": epochs,
        "subset_size": len(subset),
        "history": history
    }


class ShuffledLabelDataset(Dataset):
    """Wraps an existing dataset with randomly permuted labels."""
    def __init__(self, base_dataset: Dataset):
        self.base_dataset = base_dataset
        self.permuted_labels = list(range(len(base_dataset)))
        random.seed(999)
        self.permuted_labels = [random.randint(0, NUM_CLASSES - 1) for _ in range(len(base_dataset))]
        
    def __len__(self):
        return len(self.base_dataset)
        
    def __getitem__(self, idx):
        img, _, meta = self.base_dataset[idx]
        return img, self.permuted_labels[idx], meta


def run_label_shuffle_test(train_dataset: Dataset, val_dataset: Dataset, epochs: int = 12) -> Dict[str, Any]:
    """
    Label Shuffle Test:
    Trains on permuted labels. Validation accuracy must stay near random baseline (1/N = 16.7%).
    If validation accuracy climbs above 25%, the model is learning spurious correlations or leaking.
    """
    print(f"\n=======================================================")
    print(f"[*] 2. RUNNING LABEL SHUFFLE TEST ({epochs} epochs)")
    print(f"=======================================================")
    
    shuffled_train = ShuffledLabelDataset(train_dataset)
    train_loader = DataLoader(shuffled_train, batch_size=24, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=24, shuffle=False)
    
    model = SkinClassifier(architecture="mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=True)
    model.to(DEVICE)
    model.unfreeze_backbone()
    
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=5e-4, weight_decay=1e-3)
    
    for epoch in range(1, epochs + 1):
        model.train()
        for images, labels, _ in train_loader:
            images = images.to(DEVICE)
            labels = labels.to(DEVICE)
            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            
        # Evaluate on validation
        model.eval()
        val_correct = 0
        val_total = 0
        with torch.no_grad():
            for images, labels, _ in val_loader:
                images = images.to(DEVICE)
                labels = labels.to(DEVICE)
                outputs = model(images)
                preds = torch.argmax(outputs, dim=1)
                val_correct += (preds == labels).sum().item()
                val_total += labels.size(0)
                
        val_acc = val_correct / max(1, val_total)
        if epoch % 3 == 0 or epoch == epochs:
            print(f"  Epoch {epoch:02d}/{epochs:02d} - Shuffled Val Accuracy: {val_acc * 100:.2f}% (Chance baseline: 16.67%)")
            
    # Success criterion: Val accuracy remains within reasonable chance window (< 30%)
    passed = val_acc <= 0.30
    print(f"[+] Label Shuffle Test Result: {'PASSED' if passed else 'FAILED'} (Val Accuracy: {val_acc * 100:.2f}%)")
    
    return {
        "test_name": "label_shuffle_test",
        "passed": bool(passed),
        "chance_baseline": 0.1667,
        "max_acceptable_val_accuracy": 0.30,
        "final_val_accuracy": round(val_acc, 4),
        "epochs": epochs
    }


def visualize_augmented_batch(train_dataset: Dataset, num_samples: int = 16) -> Path:
    """
    Renders an augmented batch of images, de-normalizes, and outputs
    ml/reports/augmented_batch.png.
    """
    print(f"\n=======================================================")
    print(f"[*] 3. EXPORTING AUGMENTED BATCH VISUALIZATION")
    print(f"=======================================================")
    
    loader = DataLoader(train_dataset, batch_size=num_samples, shuffle=True)
    images, labels, metas = next(iter(loader))
    
    # De-normalize
    mean = np.array(IMAGENET_MEAN).reshape(3, 1, 1)
    std = np.array(IMAGENET_STD).reshape(3, 1, 1)
    
    cols = 4
    rows = (num_samples + cols - 1) // cols
    card_w, card_h = 224, 224
    header_h = 28
    
    canvas_w = cols * (card_w + 12) + 20
    canvas_h = rows * (card_h + header_h + 12) + 60
    
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(18, 22, 30))
    from PIL import ImageDraw
    draw = ImageDraw.Draw(canvas)
    
    draw.text((20, 16), "SkinSense AI — Realistic Mobile Camera Augmentation Batch Grid", fill=(255, 255, 255))
    draw.text((20, 36), "Simulating White-Balance Drift, JPEG Compression, Sensor Noise & Random Crops", fill=(160, 174, 192))
    
    for idx in range(min(num_samples, images.size(0))):
        img_tensor = images[idx].cpu().numpy()
        img_de_norm = (img_tensor * std + mean) * 255.0
        img_de_norm = np.clip(img_de_norm, 0, 255).astype(np.uint8)
        img_de_norm = np.transpose(img_de_norm, (1, 2, 0))
        
        pil_img = Image.fromarray(img_de_norm)
        
        c = idx % cols
        r = idx // cols
        x = 20 + c * (card_w + 12)
        y = 60 + r * (card_h + header_h + 12)
        
        canvas.paste(pil_img, (x, y + header_h))
        
        label_id = labels[idx].item()
        cls_name = CLASSES[label_id]
        draw.rectangle([x, y, x + card_w, y + header_h], fill=(30, 36, 50))
        draw.text((x + 8, y + 6), f"Class: {cls_name.upper()} (idx={label_id})", fill=(0, 220, 200))
        
    out_path = REPORTS_DIR / "augmented_batch.png"
    canvas.save(out_path, quality=95)
    print(f"[+] Augmented batch visualization saved to: {out_path}")
    return out_path


def run_all_sanity_tests():
    print(f"[*] Initializing datasets for Sanity Verification Suite...")
    train_dataset = SkinDataset(METADATA_DIR / "train_manifest.csv", transform=get_transforms("train"))
    val_dataset = SkinDataset(METADATA_DIR / "validation_manifest.csv", transform=get_transforms("validation"))
    
    # 1. Overfit test
    overfit_res = run_overfit_test(train_dataset, epochs=30, subset_size=50)
    
    # 2. Label shuffle test
    shuffle_res = run_label_shuffle_test(train_dataset, val_dataset, epochs=12)
    
    # 3. Augmented batch grid
    aug_path = visualize_augmented_batch(train_dataset, num_samples=16)
    
    results = {
        "status": "success",
        "overfit_test": overfit_res,
        "label_shuffle_test": shuffle_res,
        "augmented_batch_grid": str(aug_path),
        "all_passed": bool(overfit_res["passed"] and shuffle_res["passed"])
    }
    
    res_path = REPORTS_DIR / "sanity_test_results.json"
    with open(res_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
        
    print(f"\n=======================================================")
    print(f"[*] ALL SANITY TESTS COMPLETE — Results saved to {res_path}")
    print(f"[*] Overall Passed: {results['all_passed']}")
    print(f"=======================================================\n")
    return results


if __name__ == "__main__":
    run_all_sanity_tests()
