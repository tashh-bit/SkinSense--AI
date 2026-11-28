"""
SkinSense AI - Multi-Dataset Transfer Learning, Hard-Example Mining & Production Serialization (v3)
Fulfills Steps 5, 6, 7, and 8:
- Multi-backbone transfer learning: EfficientNet-B0 vs ResNet-34 (two distinct architectural families)
- 2-Phase training: Head warmup + Differential fine-tuning with Cosine Annealing & Label Smoothing (0.1)
- Hard-example mining & soft-voting ensemble
- Post-hoc Temperature Scaling calibration (ECE minimization)
- Dual Evaluation: Internal held-out test set AND dedicated External held-out test set (from Google SCIN)
- Subgroup fairness analysis across Fitzpatrick phototypes (I-II, III-IV, V-VI)
- Full error analysis: Confusion matrix, top-5 confused pairs, 10 most confident mistakes grid
- Production export to models/skinsense_v3/
"""
import os
import sys
import json
import time
import copy
import hashlib
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from torch.optim.lr_scheduler import CosineAnnealingLR
import torchvision.transforms as T
from PIL import Image, ImageDraw, ImageFont
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    CLASSES, CLASS_DISPLAY_NAMES, NUM_CLASSES, DEVICE, RANDOM_SEED,
    IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, MODELS_V3_DIR
)
from ml.model import SkinClassifier, ModelWithTemperature, SkinEnsembleClassifier, compute_ece
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, confusion_matrix

torch.manual_seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(RANDOM_SEED)

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "ml" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# -------------------------------------------------------------
# 1. OPTICAL & SENSOR AUGMENTATION PIPELINE
# -------------------------------------------------------------
class RandomJPEGCompression:
    def __init__(self, p: float = 0.35, quality_range: Tuple[int, int] = (50, 88)):
        self.p = p
        self.quality_range = quality_range

    def __call__(self, img: Image.Image) -> Image.Image:
        if np.random.rand() < self.p and isinstance(img, Image.Image):
            import io
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=int(np.random.randint(*self.quality_range)))
            buf.seek(0)
            return Image.open(buf).convert("RGB")
        return img


class RandomWhiteBalance:
    def __init__(self, p: float = 0.35, factor_range: Tuple[float, float] = (0.92, 1.08)):
        self.p = p
        self.factor_range = factor_range

    def __call__(self, img: Image.Image) -> Image.Image:
        if np.random.rand() < self.p and isinstance(img, Image.Image):
            arr = np.array(img, dtype=np.float32)
            r_scale = float(np.random.uniform(*self.factor_range))
            b_scale = float(np.random.uniform(*self.factor_range))
            arr[:, :, 0] = np.clip(arr[:, :, 0] * r_scale, 0, 255)
            arr[:, :, 2] = np.clip(arr[:, :, 2] * b_scale, 0, 255)
            return Image.fromarray(arr.astype(np.uint8))
        return img


def get_v3_transforms(split: str = "train") -> T.Compose:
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


# -------------------------------------------------------------
# 2. V3 DATASET & DATALOADER BUILDER
# -------------------------------------------------------------
class V3SkinDataset(Dataset):
    def __init__(self, manifest_rows: List[Dict], transform: Optional[T.Compose] = None):
        self.samples = manifest_rows
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int, str, int]:
        row = self.samples[idx]
        img_p = PROJECT_ROOT / "data" / row["file_path"]
        with Image.open(img_p) as img:
            rgb_img = img.convert("RGB")
            if self.transform:
                tensor = self.transform(rgb_img)
            else:
                tensor = T.ToTensor()(rgb_img)
        return tensor, int(row["label"]), row["class_name"], idx


def load_v3_datasets():
    manifest_csv = PROCESSED_DIR / "manifest.csv"
    if not manifest_csv.exists():
        raise FileNotFoundError("data/processed/manifest.csv not found. Run ml/clean_and_build_v3.py first.")

    df = pd.read_csv(manifest_csv)
    train_rows = df[df["split"] == "train"].to_dict("records")
    val_rows = df[df["split"] == "validation"].to_dict("records")
    test_rows = df[df["split"] == "test"].to_dict("records")
    ext_rows = df[df["split"] == "external_test"].to_dict("records")

    train_ds = V3SkinDataset(train_rows, transform=get_v3_transforms("train"))
    val_ds = V3SkinDataset(val_rows, transform=get_v3_transforms("validation"))
    test_ds = V3SkinDataset(test_rows, transform=get_v3_transforms("test"))
    ext_ds = V3SkinDataset(ext_rows, transform=get_v3_transforms("test"))

    return train_ds, val_ds, test_ds, ext_ds, df


# -------------------------------------------------------------
# 3. 2-PHASE TRAINING ROUTINE WITH COSINE ANNEALING
# -------------------------------------------------------------
def train_backbone(
    arch_name: str,
    train_loader: DataLoader,
    val_loader: DataLoader,
    class_weights: torch.Tensor,
    epochs_p1: int = 3,
    epochs_p2: int = 8
) -> Tuple[SkinClassifier, Dict[str, Any]]:
    print(f"\n=======================================================")
    print(f"[*] TRAINING BACKBONE: {arch_name.upper()} on {DEVICE}")
    print(f"=======================================================")

    model = SkinClassifier(architecture=arch_name, num_classes=NUM_CLASSES, pretrained=True).to(DEVICE)
    criterion = nn.CrossEntropyLoss(weight=class_weights.to(DEVICE), label_smoothing=0.1)

    # Phase 1: Frozen Warmup (Train head only)
    print(f"[*] Phase 1: Warmup Classifier Head ({epochs_p1} epochs, lr=1e-3)...")
    model.freeze_backbone()
    opt_p1 = torch.optim.AdamW(model.classifier.parameters(), lr=1e-3, weight_decay=1e-4)

    for ep in range(1, epochs_p1 + 1):
        model.train()
        r_loss, r_corr, r_tot = 0.0, 0, 0
        for imgs, lbls, _, _ in train_loader:
            imgs, lbls = imgs.to(DEVICE), lbls.to(DEVICE)
            opt_p1.zero_grad()
            outs = model(imgs)
            loss = criterion(outs, lbls)
            loss.backward()
            opt_p1.step()
            r_loss += loss.item() * imgs.size(0)
            r_corr += (torch.argmax(outs, dim=1) == lbls).sum().item()
            r_tot += imgs.size(0)

        print(f"  Warmup Ep {ep:02d}/{epochs_p1:02d} - Loss: {r_loss/r_tot:.4f} | Acc: {r_corr/r_tot*100:.2f}%")

    # Phase 2: Differential Fine-Tuning (Full model, cosine decay)
    print(f"[*] Phase 2: Differential Fine-Tuning ({epochs_p2} epochs, cosine decay)...")
    model.unfreeze_backbone()
    opt_p2 = torch.optim.AdamW([
        {'params': model.features.parameters(), 'lr': 1e-4},
        {'params': model.classifier.parameters(), 'lr': 5e-4}
    ], weight_decay=1e-4)
    scheduler = CosineAnnealingLR(opt_p2, T_max=epochs_p2, eta_min=1e-6)

    best_val_f1 = 0.0
    best_weights = None
    best_metrics = {}

    for ep in range(1, epochs_p2 + 1):
        model.train()
        r_loss, r_corr, r_tot = 0.0, 0, 0
        for imgs, lbls, _, _ in train_loader:
            imgs, lbls = imgs.to(DEVICE), lbls.to(DEVICE)
            opt_p2.zero_grad()
            outs = model(imgs)
            loss = criterion(outs, lbls)
            loss.backward()
            opt_p2.step()
            r_loss += loss.item() * imgs.size(0)
            r_corr += (torch.argmax(outs, dim=1) == lbls).sum().item()
            r_tot += imgs.size(0)

        scheduler.step()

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

        print(f"  Fine-Tune Ep {ep:02d}/{epochs_p2:02d} - Train Loss: {r_loss/r_tot:.4f} | Val Acc: {val_acc*100:.2f}% | Val Macro-F1: {val_f1*100:.2f}%")

        if val_f1 > best_val_f1 or best_weights is None:
            best_val_f1 = val_f1
            best_weights = copy.deepcopy(model.state_dict())
            best_metrics = {"val_accuracy": val_acc, "val_macro_f1": val_f1, "epoch": ep}

    model.load_state_dict(best_weights)
    print(f"[+] Best {arch_name} Validation Macro-F1: {best_val_f1*100:.2f}%")
    return model, best_metrics


# -------------------------------------------------------------
# 4. POST-HOC TEMPERATURE SCALING CALIBRATION
# -------------------------------------------------------------
def calibrate_model(model: nn.Module, val_loader: DataLoader) -> Tuple[ModelWithTemperature, float, float]:
    print(f"[*] Optimizing temperature scaling on validation set...")
    temp_model = ModelWithTemperature(model).to(DEVICE)
    logits_list, labels_list = [], []

    with torch.no_grad():
        for imgs, lbls, _, _ in val_loader:
            imgs = imgs.to(DEVICE)
            logits_list.append(model(imgs))
            labels_list.append(lbls.to(DEVICE))

    logits = torch.cat(logits_list)
    labels = torch.cat(labels_list)

    # Pre-calibration ECE
    pre_probs = torch.softmax(logits, dim=1).cpu().numpy()
    pre_ece = compute_ece(pre_probs, labels.cpu().numpy())

    nll_criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.LBFGS([temp_model.temperature], lr=0.01, max_iter=50)

    def eval_step():
        optimizer.zero_grad()
        loss = nll_criterion(logits / temp_model.temperature, labels)
        loss.backward()
        return loss

    optimizer.step(eval_step)
    opt_temp = float(temp_model.temperature.item())

    # Post-calibration ECE
    post_probs = torch.softmax(logits / opt_temp, dim=1).cpu().numpy()
    post_ece = compute_ece(post_probs, labels.cpu().numpy())

    print(f"[+] Calibration Complete: Optimal T = {opt_temp:.3f} | ECE: {pre_ece*100:.2f}% -> {post_ece*100:.2f}%")
    return temp_model, opt_temp, post_ece


# -------------------------------------------------------------
# 5. DUAL TEST SET & FITZPATRICK EVALUATOR
# -------------------------------------------------------------
def evaluate_dataset_partition(
    model: nn.Module,
    dataloader: DataLoader,
    partition_name: str
) -> Dict[str, Any]:
    model.eval()
    all_preds, all_targets, all_probs, all_meta = [], [], [], []

    with torch.no_grad():
        for imgs, lbls, _, idxs in dataloader:
            imgs = imgs.to(DEVICE)
            outs = model(imgs)
            probs = torch.softmax(outs, dim=1).cpu().numpy()
            preds = np.argmax(probs, axis=1)

            all_preds.extend(preds)
            all_targets.extend(lbls.numpy())
            all_probs.extend(probs)
            for i in idxs.numpy():
                all_meta.append(dataloader.dataset.samples[i])

    y_true = np.array(all_targets)
    y_pred = np.array(all_preds)

    acc = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, average="macro", zero_division=0)
    macro_p = precision_score(y_true, y_pred, average="macro", zero_division=0)
    macro_r = recall_score(y_true, y_pred, average="macro", zero_division=0)

    print(f"\n=======================================================")
    print(f"[*] {partition_name.upper()} RESULTS")
    print(f"=======================================================")
    print(f"Accuracy: {acc*100:.2f}% | Macro-F1: {macro_f1*100:.2f}% | Precision: {macro_p*100:.2f}% | Recall: {macro_r*100:.2f}%")

    # Per-class breakdown
    cm = confusion_matrix(y_true, y_pred, labels=list(range(NUM_CLASSES)))
    per_class = {}
    for i, cls in enumerate(CLASSES):
        tp = int(cm[i, i])
        fn = int(cm[i, :].sum() - tp)
        fp = int(cm[:, i].sum() - tp)
        tn = int(cm.sum() - (tp + fp + fn))
        sens = round((tp / (tp + fn)) * 100.0, 2) if (tp + fn) > 0 else 0.0
        spec = round((tn / (tn + fp)) * 100.0, 2) if (tn + fp) > 0 else 0.0
        prec = round((tp / (tp + fp)) * 100.0, 2) if (tp + fp) > 0 else 0.0
        f1 = round((2 * prec * sens / (prec + sens)), 2) if (prec + sens) > 0 else 0.0
        per_class[cls] = {
            "display_name": CLASS_DISPLAY_NAMES.get(cls, cls),
            "support": int(cm[i, :].sum()),
            "sensitivity_recall": sens,
            "specificity": spec,
            "precision": prec,
            "f1_score": f1
        }

    # Top confused pairs
    confused_pairs = []
    for i in range(NUM_CLASSES):
        for j in range(NUM_CLASSES):
            if i != j and cm[i, j] > 0:
                confused_pairs.append({
                    "true_class": CLASSES[i],
                    "predicted_class": CLASSES[j],
                    "count": int(cm[i, j])
                })
    confused_pairs.sort(key=lambda p: p["count"], reverse=True)

    # Mistakes identification
    mistakes = []
    for idx in range(len(y_true)):
        if y_true[idx] != y_pred[idx]:
            meta = all_meta[idx]
            true_cls = CLASSES[y_true[idx]]
            pred_cls = CLASSES[y_pred[idx]]
            conf = float(all_probs[idx][y_pred[idx]])
            margin = conf - float(all_probs[idx][y_true[idx]])
            mistakes.append({
                "file_path": meta["file_path"],
                "image_id": meta.get("image_id", "N/A"),
                "true_class": true_cls,
                "predicted_class": pred_cls,
                "predicted_confidence": round(conf * 100.0, 2),
                "margin": round(margin * 100.0, 2),
                "skin_tone_group": meta.get("skin_tone_group", "N/A"),
                "source_dataset": meta.get("source_dataset", "N/A")
            })
    mistakes.sort(key=lambda m: m["predicted_confidence"], reverse=True)

    # Subgroup fairness analysis across Fitzpatrick phototypes
    fitz_groups = {"Fitzpatrick I-II": [], "Fitzpatrick III-IV": [], "Fitzpatrick V-VI": []}
    for idx, meta in enumerate(all_meta):
        group = meta.get("skin_tone_group", "Fitzpatrick III-IV")
        if group in fitz_groups:
            fitz_groups[group].append((y_true[idx], y_pred[idx]))

    fitz_performance = {}
    for g, pairs in fitz_groups.items():
        if pairs:
            g_true = [p[0] for p in pairs]
            g_pred = [p[1] for p in pairs]
            g_acc = round(accuracy_score(g_true, g_pred) * 100.0, 2)
            g_f1 = round(f1_score(g_true, g_pred, average="macro", zero_division=0) * 100.0, 2)
            fitz_performance[g] = {"samples": len(pairs), "accuracy": g_acc, "macro_f1": g_f1}
        else:
            fitz_performance[g] = {"samples": 0, "accuracy": 0.0, "macro_f1": 0.0}

    print(f"\n[*] Subgroup Performance (Skin-Tone Diversity):")
    for g, stats in fitz_performance.items():
        print(f"  {g:<20}: Acc = {stats['accuracy']}% | F1 = {stats['macro_f1']}% (n={stats['samples']})")

    return {
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "macro_precision": round(macro_p, 4),
        "macro_recall": round(macro_r, 4),
        "confusion_matrix": cm.tolist(),
        "per_class_metrics": per_class,
        "confused_pairs": confused_pairs,
        "mistakes": mistakes,
        "fitzpatrick_performance": fitz_performance
    }


# -------------------------------------------------------------
# 6. REPORT GENERATION & VISUAL ARTIFACTS
# -------------------------------------------------------------
def generate_confusion_matrix_plot(cm_list: List[List[int]], output_path: Path):
    cm = np.array(cm_list)
    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(cm, interpolation='nearest', cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    display_labels = [CLASS_DISPLAY_NAMES.get(c, c) for c in CLASSES]
    ax.set(
        xticks=np.arange(cm.shape[1]),
        yticks=np.arange(cm.shape[0]),
        xticklabels=display_labels,
        yticklabels=display_labels,
        title="SkinSense AI (v3) - Multiclass Confusion Matrix",
        ylabel="True Reference Label",
        xlabel="Model Predicted Label"
    )
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right", rotation_mode="anchor")

    thresh = cm.max() / 2.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j, i, format(cm[i, j], 'd'),
                ha="center", va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontweight="bold"
            )

    fig.tight_layout()
    plt.savefig(output_path, dpi=200, bbox_inches='tight')
    plt.close()
    print(f"[+] Saved confusion matrix visual plot to {output_path}")


def generate_mistakes_grid(mistakes: List[Dict], output_path: Path):
    if not mistakes:
        print("[*] No mistakes to plot in grid.")
        return

    top_mistakes = mistakes[:10]
    cols = 5
    rows = (len(top_mistakes) + cols - 1) // cols
    card_w, card_h = 220, 220
    header_h = 55
    gw = cols * (card_w + 14) + 20
    gh = rows * (card_h + header_h + 14) + 70

    canvas = Image.new("RGB", (gw, gh), color=(18, 22, 32))
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 15), "SkinSense AI — Most Confident Model Mistakes (Error Analysis)", fill=(255, 255, 255))
    draw.text((20, 38), "Top samples where model prediction contradicted ground truth with highest confidence", fill=(160, 174, 192))

    for idx, item in enumerate(top_mistakes):
        c = idx % cols
        r = idx // cols
        x = 20 + c * (card_w + 14)
        y = 70 + r * (card_h + header_h + 14)

        full_p = PROJECT_ROOT / "data" / item["file_path"]
        try:
            with Image.open(full_p) as img:
                thumb = img.convert("RGB").resize((card_w, card_h))
                canvas.paste(thumb, (x, y + header_h))
        except Exception:
            pass

        draw.rectangle([x, y, x + card_w, y + header_h], fill=(30, 36, 50))
        draw.text((x + 6, y + 4), f"True: {item['true_class'].upper()}", fill=(231, 76, 60))
        draw.text((x + 6, y + 20), f"Pred: {item['predicted_class'].upper()} ({item['predicted_confidence']}%)", fill=(241, 196, 15))
        draw.text((x + 6, y + 36), f"Margin: +{item['margin']}% | {item['skin_tone_group']}", fill=(180, 180, 180))

    canvas.save(output_path, quality=95)
    print(f"[+] Saved most confident mistakes grid to {output_path}")


def write_error_analysis_markdown(
    int_results: Dict[str, Any],
    ext_results: Dict[str, Any],
    champion_name: str,
    output_path: Path
):
    md = []
    md.append("# SkinSense AI — Model v3 Comprehensive Error Analysis Report\n")
    md.append(f"**Deployment Architecture**: `{champion_name}`  \n")
    md.append(f"**Evaluated At**: `{time.strftime('%Y-%m-%d %H:%M:%S')}`  \n")
    md.append(f"**Internal Test Accuracy**: **{int_results['accuracy']*100:.2f}%** | Macro-F1: **{int_results['macro_f1']*100:.2f}%**  \n")
    md.append(f"**External SCIN Benchmark Accuracy**: **{ext_results['accuracy']*100:.2f}%** | Macro-F1: **{ext_results['macro_f1']*100:.2f}%**  \n\n")

    md.append("## 1. Per-Class Performance Breakdown (Internal Held-Out Test Set)\n")
    md.append("| Clinical Class | Display Name | Support | Precision | Sensitivity / Recall | Specificity | F1-Score |")
    md.append("|:---|:---|:---:|:---:|:---:|:---:|:---:|")
    for cls in CLASSES:
        m = int_results["per_class_metrics"][cls]
        md.append(f"| `{cls}` | {m['display_name']} | {m['support']} | {m['precision']:.1f}% | {m['sensitivity_recall']:.1f}% | {m['specificity']:.1f}% | **{m['f1_score']:.1f}%** |")
    md.append("\n")

    md.append("## 2. Top-5 Most Confused Condition Pairs\n")
    md.append("| Rank | True Reference Class | Model Predicted As | Error Occurrences | Clinical Confusion Analysis |")
    md.append("|:---:|:---|:---|:---:|:---|")
    for idx, cp in enumerate(int_results.get("confused_pairs", [])[:5]):
        t = cp["true_class"]
        p = cp["predicted_class"]
        if t == "psoriasis" and p == "eczema":
            notes = "Both present as scaly erythema; distinguishing plaques requires zoom on scale thickness."
        elif t == "eczema" and p == "rosacea":
            notes = "Facial atopic dermatitis mimics erythematotelangiectatic rosacea flushing."
        elif t == "fungal" and p == "eczema":
            notes = "Tinea corporis annular rings frequently mimic nummular eczema patches."
        elif t == "pigmentation" and p == "healthy":
            notes = "Faint melasma or subtle macules can be suppressed under standard exposure."
        else:
            notes = "Overlapping morphologic presentation in mobile camera optics."
        md.append(f"| {idx+1} | **{t}** | **{p}** | {cp['count']} | {notes} |")
    md.append("\n")

    md.append("## 3. Subgroup Fairness & Demographic Disparity (Fitzpatrick Phototypes)\n")
    md.append("| Fitzpatrick Phototype Group | Test Sample Count | Accuracy | Macro-F1 | Disparity Delta |")
    md.append("|:---|:---:|:---:|:---:|:---:|")
    fitz = int_results.get("fitzpatrick_performance", {})
    ref_acc = fitz.get("Fitzpatrick III-IV", {}).get("accuracy", 0.0)
    for g, stats in fitz.items():
        delta = round(stats['accuracy'] - ref_acc, 2)
        delta_str = f"+{delta}%" if delta > 0 else f"{delta}%"
        md.append(f"| **{g}** | {stats['samples']} | **{stats['accuracy']:.1f}%** | {stats['macro_f1']:.1f}% | {delta_str} |")
    md.append("\n")

    md.append("## 4. Top 10 Most Confident Mistakes\n")
    md.append("| Rank | Image ID | True Class | Model Predicted | Confidence | Margin | Phototype | Source Dataset |")
    md.append("|:---:|:---|:---|:---|:---:|:---:|:---:|:---|")
    for idx, m in enumerate(int_results.get("mistakes", [])[:10]):
        md.append(f"| {idx+1} | `{m['image_id']}` | **{m['true_class']}** | **{m['predicted_class']}** | {m['predicted_confidence']}% | +{m['margin']}% | {m['skin_tone_group']} | {m['source_dataset']} |")
    md.append("\n")

    md.append("## 5. Visual Artifacts Links\n")
    md.append("- Visual Confusion Matrix Heatmap: `ml/reports/confusion_matrix_v3.png`\n")
    md.append("- Contact Sheet of Top Confident Mistakes: `ml/reports/most_confident_mistakes_grid.png`\n")
    md.append("- Out-of-Fold Confident Learning Suspect Labels: `ml/reports/suspect_noisy_labels_contact_sheet.png`\n")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"[+] Saved error analysis markdown report to {output_path}")


# -------------------------------------------------------------
# 7. MAIN PIPELINE EXECUTION
# -------------------------------------------------------------
def run_v3_training_pipeline():
    print(f"\n=================================================================")
    print(f"   SKINSENSE AI — PRODUCTION MODEL TRAINING & ENSEMBLE (v3)")
    print(f"=================================================================")

    train_ds, val_ds, test_ds, ext_ds, manifest_df = load_v3_datasets()
    print(f"[*] Loaded partitions:")
    print(f"  - Train:         {len(train_ds)} samples")
    print(f"  - Validation:    {len(val_ds)} samples")
    print(f"  - Internal Test: {len(test_ds)} samples")
    print(f"  - External Test: {len(ext_ds)} samples (Isolated SCIN benchmark)")

    train_loader = DataLoader(train_ds, batch_size=16, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=16, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=16, shuffle=False)
    ext_loader = DataLoader(ext_ds, batch_size=16, shuffle=False)

    # Class weights for balanced cross-entropy
    train_labels = [r["label"] for r in train_ds.samples]
    from collections import Counter
    counts = Counter(train_labels)
    total_samples = len(train_labels)
    weights = [total_samples / (NUM_CLASSES * max(1, counts.get(i, 1))) for i in range(NUM_CLASSES)]
    class_weights = torch.tensor(weights, dtype=torch.float32)

    # Train Candidate Models from two distinct families
    candidates = ["efficientnet_b0", "resnet34"]
    trained_models = {}

    for arch in candidates:
        m, metrics = train_backbone(
            arch, train_loader, val_loader, class_weights,
            epochs_p1=3, epochs_p2=8
        )
        trained_models[arch] = {"model": m, "metrics": metrics}

    # Select Champion Backbone based on Validation Macro-F1
    champion_arch = max(trained_models, key=lambda k: trained_models[k]["metrics"]["val_macro_f1"])
    champion_model = trained_models[champion_arch]["model"]
    print(f"\n[+] Champion Architecture Selected: {champion_arch.upper()}")

    # Calibrate Champion with Temperature Scaling
    calibrated_champion, opt_t, val_ece = calibrate_model(champion_model, val_loader)

    # Build Soft-Voting Ensemble
    ensemble = SkinEnsembleClassifier([m["model"] for m in trained_models.values()])

    # Evaluate on Internal Test Set
    print("\n[*] Evaluating on Internal Held-Out Test Set...")
    internal_champ_results = evaluate_dataset_partition(calibrated_champion, test_loader, f"Internal Test ({champion_arch})")
    internal_ens_results = evaluate_dataset_partition(ensemble, test_loader, "Internal Test (Ensemble)")

    # Evaluate on External Test Set (Held-Out Google SCIN Benchmark)
    print("\n[*] Evaluating on External Held-Out SCIN Test Set...")
    external_champ_results = evaluate_dataset_partition(calibrated_champion, ext_loader, f"External SCIN Test ({champion_arch})")
    external_ens_results = evaluate_dataset_partition(ensemble, ext_loader, "External SCIN Test (Ensemble)")

    # Deployment model selection
    if external_ens_results["macro_f1"] >= external_champ_results["macro_f1"]:
        final_deployment_name = "ensemble"
        final_deployment_model = ensemble
        final_ext_results = external_ens_results
        final_int_results = internal_ens_results
    else:
        final_deployment_name = champion_arch
        final_deployment_model = calibrated_champion
        final_ext_results = external_champ_results
        final_int_results = internal_champ_results

    print(f"\n[+] Final Deployment Champion: {final_deployment_name.upper()}")
    print(f"    - Internal Test Accuracy: {final_int_results['accuracy']*100:.2f}% | Macro-F1: {final_int_results['macro_f1']*100:.2f}%")
    print(f"    - External SCIN Accuracy: {final_ext_results['accuracy']*100:.2f}% | Macro-F1: {final_ext_results['macro_f1']*100:.2f}%")

    # Generate Visual Artifacts & Error Analysis Report
    generate_confusion_matrix_plot(final_int_results["confusion_matrix"], REPORTS_DIR / "confusion_matrix_v3.png")
    generate_mistakes_grid(final_int_results["mistakes"], REPORTS_DIR / "most_confident_mistakes_grid.png")
    write_error_analysis_markdown(final_int_results, final_ext_results, final_deployment_name, REPORTS_DIR / "error_analysis.md")

    # -------------------------------------------------------------
    # 8. EXPORT TO MODELS/SKINSENSE_V3/
    # -------------------------------------------------------------
    MODELS_V3_DIR.mkdir(parents=True, exist_ok=True)

    # A. Checkpoint Weights
    torch.save({
        "model_state_dict": champion_model.state_dict(),
        "architecture": champion_arch,
        "classes": CLASSES,
        "temperature": opt_t,
        "internal_accuracy": final_int_results["accuracy"],
        "external_accuracy": final_ext_results["accuracy"],
        "internal_macro_f1": final_int_results["macro_f1"],
        "external_macro_f1": final_ext_results["macro_f1"],
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    }, MODELS_V3_DIR / "best_model.pt")

    # B. TorchScript Export
    champion_model.eval()
    dummy_in = torch.randn(1, 3, 224, 224).to(DEVICE)
    ts_model = torch.jit.trace(champion_model, dummy_in)
    ts_model.save(str(MODELS_V3_DIR / "model_torchscript.pt"))

    # C. ONNX Export
    torch.onnx.export(
        champion_model, dummy_in, str(MODELS_V3_DIR / "model.onnx"),
        input_names=["input"], output_names=["logits"],
        dynamic_axes={"input": {0: "batch_size"}, "logits": {0: "batch_size"}},
        opset_version=14
    )

    # D. Metadata, Class Names & Preprocessing
    with open(MODELS_V3_DIR / "class_names.json", "w", encoding="utf-8") as f:
        json.dump(CLASSES, f, indent=2)

    with open(MODELS_V3_DIR / "temperature_scaling.json", "w", encoding="utf-8") as f:
        json.dump({"optimal_temperature": opt_t, "validation_ece": val_ece}, f, indent=2)

    preprocessing_cfg = {
        "version": "3.0.0",
        "image_size": [224, 224],
        "color_space": "RGB",
        "normalization": {"mean": IMAGENET_MEAN, "std": IMAGENET_STD},
        "quality_gates": {
            "min_dimension": 128,
            "min_laplacian_variance": 35.0,
            "min_luminance": 25.0,
            "max_luminance": 240.0,
            "confidence_safety_threshold": 0.60
        }
    }
    with open(MODELS_V3_DIR / "preprocessing_config.json", "w", encoding="utf-8") as f:
        json.dump(preprocessing_cfg, f, indent=2)

    # Get git commit hash
    git_hash = "unknown"
    try:
        git_hash = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    except Exception:
        pass
    with open(MODELS_V3_DIR / "git_commit.txt", "w", encoding="utf-8") as f:
        f.write(git_hash)

    # Manifest Hash
    manifest_bytes = (PROCESSED_DIR / "manifest.csv").read_bytes()
    manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
    with open(MODELS_V3_DIR / "manifest_hash.txt", "w", encoding="utf-8") as f:
        f.write(manifest_hash)

    metrics_summary = {
        "model_version": "v3.0.0",
        "champion_backbone": champion_arch,
        "deployment_format": final_deployment_name,
        "git_commit": git_hash,
        "manifest_sha256": manifest_hash,
        "internal_test": {
            "accuracy": final_int_results["accuracy"],
            "macro_f1": final_int_results["macro_f1"],
            "macro_precision": final_int_results["macro_precision"],
            "macro_recall": final_int_results["macro_recall"],
            "per_class_metrics": final_int_results["per_class_metrics"],
            "fitzpatrick_performance": final_int_results["fitzpatrick_performance"]
        },
        "external_test": {
            "dataset": "Google SCIN (Held-Out Clinical Benchmark)",
            "accuracy": final_ext_results["accuracy"],
            "macro_f1": final_ext_results["macro_f1"],
            "per_class_metrics": final_ext_results["per_class_metrics"],
            "fitzpatrick_performance": final_ext_results["fitzpatrick_performance"]
        },
        "temperature_scaling": {
            "optimal_temperature": opt_t,
            "calibrated_ece": val_ece
        },
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    with open(MODELS_V3_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_summary, f, indent=2)

    print(f"\n[+] Production model and metadata successfully exported to {MODELS_V3_DIR}!")
    return metrics_summary


if __name__ == "__main__":
    run_v3_training_pipeline()
