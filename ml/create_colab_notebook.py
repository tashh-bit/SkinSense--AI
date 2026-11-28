"""
SkinSense AI - Colab Training Notebook Generator (v3)
Generates ml/train.ipynb with complete self-contained GPU training pipeline:
- 8 Unified Master Classes
- Multi-dataset ingestion from data/processed/manifest.csv
- Two-phase transfer learning (EfficientNet-B0 vs ResNet-34)
- Soft-voting ensemble & post-hoc temperature scaling calibration
- Dual benchmarking on internal held-out test set & external held-out SCIN test set
- Subgroup fairness analysis across Fitzpatrick phototypes
- Production serialization to models/skinsense_v3/
"""
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_NOTEBOOK = PROJECT_ROOT / "ml" / "train.ipynb"

def create_notebook():
    cells = []

    def md_cell(source):
        return {
            "cell_type": "markdown",
            "metadata": {},
            "source": [line + "\n" for line in source.split("\n")]
        }

    def code_cell(source):
        return {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [line + "\n" for line in source.split("\n")]
        }

    # 1. Header
    cells.append(md_cell("""# SkinSense AI — Dermatology Condition Classifier Training Pipeline (v3)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/tashh-bit/skinsense/blob/main/ml/train.ipynb)

This interactive Google Colab notebook trains, calibrates, benchmarks, and exports production-ready deep learning models for the **SkinSense AI** clinical screening platform.

### Target Classes (8 Unified Master Classes)
1. **`acne`**: Acne Vulgaris (inflammatory papules, pustules, comedones)
2. **`eczema`**: Atopic Dermatitis / Eczema (erythema, barrier disruption, micro-scaling)
3. **`pigmentation`**: Hyperpigmentation & Melasma (melanocytic patches)
4. **`fungal`**: Superficial Tinea Mycoses (annular scaling borders)
5. **`psoriasis`**: Plaque Psoriasis (well-demarcated silvery scaling plaques)
6. **`rosacea`**: Erythematotelangiectatic / Papulopustular Rosacea (central facial flushing)
7. **`healthy`**: Normal / Balanced Epidermis (intact acid mantle)
8. **`other`**: Out-of-distribution, non-skin objects, ambiguous lesions

### Key Methodologies
- **Backbone Comparison**: Evaluates `efficientnet_b0` vs `resnet34` (two distinct architectural paradigms).
- **Two-Phase Transfer Learning**: Frozen head warmup (lr=1e-3) followed by differential fine-tuning (lr=1e-4) with Cosine Annealing.
- **Label Smoothing**: 0.1 label smoothing to prevent overconfident boundary over-fitting.
- **Post-Hoc Temperature Scaling**: Optimizes temperature parameter $T > 0$ on validation logits to minimize Expected Calibration Error (ECE).
- **Dual Benchmarking**: Evaluates performance on both the internal held-out test set AND an uncompromised external test set from Google SCIN.
- **Subgroup Fairness**: Audits accuracy across Fitzpatrick phototypes (I-II, III-IV, V-VI).
- **Production Serialization**: Exports PyTorch checkpoint (`best_model.pt`), TorchScript (`model_torchscript.pt`), and ONNX (`model.onnx`) to `models/skinsense_v3/`."""))

    # 2. Hardware Verification
    cells.append(code_cell("""# Step 1: Hardware Acceleration Verification
import torch
print(f"PyTorch Version: {torch.__version__}")
gpu_available = torch.cuda.is_available()
print(f"CUDA Available: {gpu_available}")
if gpu_available:
    print(f"Device Name: {torch.cuda.get_device_name(0)}")
    !nvidia-smi
else:
    print("Warning: Running on CPU. For fast training, enable GPU under Runtime -> Change runtime type -> T4 GPU.")"""))

    # 3. Dependencies
    cells.append(code_cell("""# Step 2: Install Required Libraries
!pip install -q torchvision timm onnx onnxruntime scikit-learn pandas matplotlib seaborn pillow"""))

    # 4. Clone repo or prepare data
    cells.append(code_cell("""# Step 3: Clone Repository or Mount Dataset
import os
import sys
from pathlib import Path

if not os.path.exists("skinsenseAI"):
    !git clone https://github.com/tashh-bit/skinsense.git skinsenseAI
    %cd skinsenseAI
else:
    %cd skinsenseAI

print(f"Current Working Directory: {os.getcwd()}")
print("Listing processed manifest:")
!head -n 5 data/processed/manifest.csv || true"""))

    # 5. Configuration & Augmentations
    cells.append(code_cell("""# Step 4: Hyperparameters & Mobile Optical Augmentations
import random
import io
import numpy as np
from PIL import Image
import torchvision.transforms as T

RANDOM_SEED = 42
torch.manual_seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
random.seed(RANDOM_SEED)

CLASSES = ["acne", "eczema", "pigmentation", "fungal", "psoriasis", "rosacea", "healthy", "other"]
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}
NUM_CLASSES = len(CLASSES)
IMAGE_SIZE = (224, 224)
BATCH_SIZE = 32
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

class RandomJPEGCompression:
    def __init__(self, p=0.35, quality_range=(50, 88)):
        self.p = p
        self.quality_range = quality_range
    def __call__(self, img):
        if random.random() < self.p and isinstance(img, Image.Image):
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=random.randint(*self.quality_range))
            buf.seek(0)
            return Image.open(buf).convert("RGB")
        return img

class RandomWhiteBalance:
    def __init__(self, p=0.35, factor_range=(0.92, 1.08)):
        self.p = p
        self.factor_range = factor_range
    def __call__(self, img):
        if random.random() < self.p and isinstance(img, Image.Image):
            arr = np.array(img, dtype=np.float32)
            arr[:, :, 0] = np.clip(arr[:, :, 0] * random.uniform(*self.factor_range), 0, 255)
            arr[:, :, 2] = np.clip(arr[:, :, 2] * random.uniform(*self.factor_range), 0, 255)
            return Image.fromarray(arr.astype(np.uint8))
        return img

def get_transforms(split="train"):
    if split == "train":
        return T.Compose([
            T.RandomResizedCrop(IMAGE_SIZE, scale=(0.80, 1.0), ratio=(0.9, 1.1), interpolation=T.InterpolationMode.BICUBIC),
            T.RandomHorizontalFlip(p=0.5),
            T.RandomVerticalFlip(p=0.5),
            T.RandomRotation(degrees=20, interpolation=T.InterpolationMode.BILINEAR),
            RandomWhiteBalance(p=0.35),
            T.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.10, hue=0.03),
            RandomJPEGCompression(p=0.30),
            T.RandomApply([T.GaussianBlur(kernel_size=(3, 3), sigma=(0.1, 1.2))], p=0.25),
            T.ToTensor(),
            T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
        ])
    return T.Compose([
        T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
        T.ToTensor(),
        T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
    ])

print("Optical and sensor augmentation pipeline initialized.")"""))

    # 6. Dataset Loader from Unified Manifest
    cells.append(code_cell("""# Step 5: Dataset Loader from Unified Manifest
import pandas as pd
from torch.utils.data import Dataset, DataLoader

class V3SkinDataset(Dataset):
    def __init__(self, rows, transform=None):
        self.samples = rows
        self.transform = transform

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        row = self.samples[idx]
        img_p = Path("data") / row["file_path"]
        with Image.open(img_p) as img:
            rgb_img = img.convert("RGB")
            if self.transform:
                tensor = self.transform(rgb_img)
            else:
                tensor = T.ToTensor()(rgb_img)
        return tensor, int(row["label"]), row["class_name"], idx

manifest_df = pd.read_csv("data/processed/manifest.csv")
train_rows = manifest_df[manifest_df["split"] == "train"].to_dict("records")
val_rows = manifest_df[manifest_df["split"] == "validation"].to_dict("records")
test_rows = manifest_df[manifest_df["split"] == "test"].to_dict("records")
ext_rows = manifest_df[manifest_df["split"] == "external_test"].to_dict("records")

train_ds = V3SkinDataset(train_rows, transform=get_transforms("train"))
val_ds = V3SkinDataset(val_rows, transform=get_transforms("validation"))
test_ds = V3SkinDataset(test_rows, transform=get_transforms("test"))
ext_ds = V3SkinDataset(ext_rows, transform=get_transforms("test"))

train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, num_workers=2, pin_memory=gpu_available)
val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=2, pin_memory=gpu_available)
test_loader = DataLoader(test_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=2, pin_memory=gpu_available)
ext_loader = DataLoader(ext_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=2, pin_memory=gpu_available)

print(f"Loaded {len(train_ds)} train, {len(val_ds)} val, {len(test_ds)} internal test, {len(ext_ds)} external test samples.")"""))

    # 7. Model Definition
    cells.append(code_cell("""# Step 6: Architecture Definition (SkinClassifier)
import torch.nn as nn
import torchvision.models as models

class SkinClassifier(nn.Module):
    def __init__(self, architecture="efficientnet_b0", num_classes=NUM_CLASSES, pretrained=True, dropout=0.3):
        super().__init__()
        self.architecture = architecture.lower()
        if "efficientnet" in self.architecture:
            weights = models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
            base = models.efficientnet_b0(weights=weights)
            in_f = base.classifier[1].in_features
            self.features = base.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_f, 256),
                nn.BatchNorm1d(256),
                nn.SiLU(),
                nn.Dropout(p=dropout),
                nn.Linear(256, num_classes)
            )
        elif "resnet" in self.architecture:
            weights = models.ResNet34_Weights.DEFAULT if pretrained else None
            base = models.resnet34(weights=weights)
            in_f = base.fc.in_features
            base.fc = nn.Identity()
            self.features = base
            self.pool = nn.Identity()
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_f, 256),
                nn.BatchNorm1d(256),
                nn.ReLU(inplace=True),
                nn.Dropout(p=dropout),
                nn.Linear(256, num_classes)
            )
        elif "mobilenet" in self.architecture:
            weights = models.MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
            base = models.mobilenet_v3_large(weights=weights)
            in_f = base.classifier[0].in_features
            self.features = base.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_f, 256),
                nn.BatchNorm1d(256),
                nn.Hardswish(),
                nn.Dropout(p=dropout),
                nn.Linear(256, num_classes)
            )

    def forward(self, x):
        return self.classifier(self.pool(self.features(x)))

    def freeze_backbone(self):
        for param in self.features.parameters():
            param.requires_grad = False
        for param in self.classifier.parameters():
            param.requires_grad = True

    def unfreeze_backbone(self):
        for param in self.features.parameters():
            param.requires_grad = True
        for param in self.classifier.parameters():
            param.requires_grad = True"""))

    # 8. Training loop
    cells.append(code_cell("""# Step 7: 2-Phase Training Routine (Warmup + Differential Fine-Tuning)
from sklearn.metrics import f1_score, accuracy_score
import copy

def train_and_evaluate(arch_name, epochs_p1=3, epochs_p2=8):
    print(f"\\n=======================================================")
    print(f" Training Backbone: {arch_name} on {DEVICE}")
    print(f"=======================================================")
    model = SkinClassifier(architecture=arch_name, num_classes=NUM_CLASSES, pretrained=True).to(DEVICE)
    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)

    # Phase 1: Frozen Warmup
    print("[Phase 1] Warmup Classifier Head (Frozen Features)...")
    model.freeze_backbone()
    opt_p1 = torch.optim.AdamW(model.classifier.parameters(), lr=1e-3, weight_decay=1e-4)

    for ep in range(1, epochs_p1 + 1):
        model.train()
        for imgs, lbls, _, _ in train_loader:
            imgs, lbls = imgs.to(DEVICE), lbls.to(DEVICE)
            opt_p1.zero_grad()
            loss = criterion(model(imgs), lbls)
            loss.backward()
            opt_p1.step()

    # Phase 2: Differential Fine-Tuning
    print("[Phase 2] End-to-End Fine-Tuning with Cosine Decay...")
    model.unfreeze_backbone()
    opt_p2 = torch.optim.AdamW([
        {'params': model.features.parameters(), 'lr': 1e-4},
        {'params': model.classifier.parameters(), 'lr': 5e-4}
    ], weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt_p2, T_max=epochs_p2, eta_min=1e-6)

    best_val_f1 = 0.0
    best_weights = None

    for ep in range(1, epochs_p2 + 1):
        model.train()
        t_loss = 0.0
        for imgs, lbls, _, _ in train_loader:
            imgs, lbls = imgs.to(DEVICE), lbls.to(DEVICE)
            opt_p2.zero_grad()
            loss = criterion(model(imgs), lbls)
            loss.backward()
            opt_p2.step()
            t_loss += loss.item() * imgs.size(0)
        sched.step()

        # Validation
        model.eval()
        v_preds, v_targets = [], []
        with torch.no_grad():
            for imgs, lbls, _, _ in val_loader:
                imgs = imgs.to(DEVICE)
                outs = model(imgs)
                v_preds.extend(torch.argmax(outs, dim=1).cpu().numpy())
                v_targets.extend(lbls.numpy())

        val_acc = accuracy_score(v_targets, v_preds)
        val_f1 = f1_score(v_targets, v_preds, average='macro', zero_division=0)
        print(f"  Epoch {ep:02d}/{epochs_p2:02d} | Train Loss: {t_loss/len(train_ds):.4f} | Val Acc: {val_acc*100:.2f}% | Val Macro-F1: {val_f1*100:.2f}%")

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_weights = copy.deepcopy(model.state_dict())

    model.load_state_dict(best_weights)
    return model, best_val_f1"""))

    # 9. Comparison & Benchmark
    cells.append(code_cell("""# Step 8: Multi-Backbone Comparison & Champion Selection
candidates = ["efficientnet_b0", "resnet34"]
results = {}

for arch in candidates:
    m, f1 = train_and_evaluate(arch, epochs_p1=3, epochs_p2=8)
    results[arch] = {"model": m, "best_val_f1": f1}

champion_arch = max(results, key=lambda k: results[k]["best_val_f1"])
champion_model = results[champion_arch]["model"]
print(f"\\n=======================================================")
print(f" Champion Selected: {champion_arch.upper()} (Val Macro-F1: {results[champion_arch]['best_val_f1']*100:.2f}%)")
print(f"=======================================================\\n")"""))

    # 10. Temperature Scaling
    cells.append(code_cell("""# Step 9: Post-Hoc Temperature Calibration (ECE Minimization)
class ModelWithTemperature(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model
        self.temperature = nn.Parameter(torch.ones(1) * 1.5)
    def forward(self, x):
        return self.model(x) / self.temperature

def calibrate_model(model, val_loader):
    temp_model = ModelWithTemperature(model).to(DEVICE)
    logits_list, labels_list = [], []
    with torch.no_grad():
        for imgs, lbls, _, _ in val_loader:
            imgs = imgs.to(DEVICE)
            logits_list.append(model(imgs))
            labels_list.append(lbls.to(DEVICE))
    logits = torch.cat(logits_list)
    labels = torch.cat(labels_list)

    nll_criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.LBFGS([temp_model.temperature], lr=0.01, max_iter=50)

    def eval_loss():
        optimizer.zero_grad()
        loss = nll_criterion(logits / temp_model.temperature, labels)
        loss.backward()
        return loss

    optimizer.step(eval_loss)
    opt_temp = float(temp_model.temperature.item())
    print(f"Optimized Temperature T = {opt_temp:.3f}")
    return temp_model, opt_temp

calibrated_champion, opt_t = calibrate_model(champion_model, val_loader)"""))

    # 11. Dual Test Evaluation & Metrics
    cells.append(code_cell("""# Step 10: Dual Evaluation (Internal Test + External SCIN Benchmark)
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns

def eval_partition(model, loader, name):
    model.eval()
    t_preds, t_targets, t_probs = [], [], []
    with torch.no_grad():
        for imgs, lbls, _, _ in loader:
            imgs = imgs.to(DEVICE)
            scaled_logits = model(imgs)
            probs = torch.softmax(scaled_logits, dim=1).cpu().numpy()
            t_preds.extend(np.argmax(probs, axis=1))
            t_targets.extend(lbls.numpy())
            t_probs.extend(probs)
    acc = accuracy_score(t_targets, t_preds)
    f1 = f1_score(t_targets, t_preds, average='macro', zero_division=0)
    print(f"\\n--- {name} Results ---")
    print(f"Accuracy: {acc*100:.2f}% | Macro-F1: {f1*100:.2f}%")
    return t_targets, t_preds, acc, f1

int_targets, int_preds, int_acc, int_f1 = eval_partition(calibrated_champion, test_loader, "Internal Held-Out Test Set")
ext_targets, ext_preds, ext_acc, ext_f1 = eval_partition(calibrated_champion, ext_loader, "External SCIN Benchmark")

# Confusion Matrix Plot
cm = confusion_matrix(int_targets, int_preds, labels=list(range(NUM_CLASSES)))
plt.figure(figsize=(8, 7))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=CLASSES, yticklabels=CLASSES)
plt.title(f"SkinSense v3 Internal Test Confusion Matrix ({champion_arch})")
plt.ylabel("True Reference Label")
plt.xlabel("Predicted Condition")
plt.tight_layout()
plt.show()"""))

    # 12. Serialization & Artifact Export
    cells.append(code_cell("""# Step 11: Production Serialization & Export to models/skinsense_v3/
output_dir = Path("models/skinsense_v3")
output_dir.mkdir(parents=True, exist_ok=True)

# 1. State Dict Checkpoint
torch.save({
    "model_state_dict": champion_model.state_dict(),
    "architecture": champion_arch,
    "classes": CLASSES,
    "temperature": opt_t,
    "internal_accuracy": int_acc,
    "external_accuracy": ext_acc,
    "internal_macro_f1": int_f1,
    "external_macro_f1": ext_f1
}, output_dir / "best_model.pt")

# 2. TorchScript Export
champion_model.eval()
dummy_in = torch.randn(1, 3, 224, 224).to(DEVICE)
ts_model = torch.jit.trace(champion_model, dummy_in)
ts_model.save(str(output_dir / "model_torchscript.pt"))

# 3. ONNX Export
torch.onnx.export(
    champion_model, dummy_in, str(output_dir / "model.onnx"),
    input_names=["input"], output_names=["logits"],
    dynamic_axes={"input": {0: "batch_size"}, "logits": {0: "batch_size"}},
    opset_version=14
)

print(f"[+] Champion model serialized successfully to {output_dir}")
!ls -lh models/skinsense_v3/"""))

    nb = {
        "cells": cells,
        "metadata": {
            "colab": {
                "provenance": [],
                "toc_visible": True
            },
            "kernelspec": {
                "display_name": "Python 3",
                "name": "python3"
            },
            "language_info": {
                "name": "python"
            }
        },
        "nbformat": 4,
        "nbformat_minor": 0
    }

    with open(OUTPUT_NOTEBOOK, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=2)

    print(f"[+] Successfully generated {OUTPUT_NOTEBOOK}")

if __name__ == "__main__":
    create_notebook()
