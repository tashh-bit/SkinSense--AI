"""
SkinSense AI - Confident Learning & Label Noise Detection Suite (Step 3)
Implements 5-Fold Cross Validation Out-of-Fold (OOF) prediction to detect noisy/suspect labels:
- Computes self-confidence score P(Y=y_i | x_i) and predicted class margins
- Exports top suspect mislabeled images per class to ml/reports/suspect_labels.json
- Generates a visual contact sheet: ml/reports/suspect_noisy_labels_contact_sheet.png
"""
import os
import sys
import csv
import json
from pathlib import Path
from typing import List, Dict, Tuple, Any

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader, Subset
from sklearn.model_selection import StratifiedKFold
from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, DEVICE
from ml.model import SkinClassifier
import torchvision.transforms as T

REPORTS_DIR = PROJECT_ROOT / "ml" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

transform = T.Compose([
    T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
    T.ToTensor(),
    T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
])

class InferredSkinDataset(Dataset):
    def __init__(self, samples):
        self.samples = samples
    def __len__(self):
        return len(self.samples)
    def __getitem__(self, idx):
        row = self.samples[idx]
        img_p = PROJECT_ROOT / "data" / row["file_path"]
        with Image.open(img_p) as img:
            tensor = transform(img.convert("RGB"))
        return tensor, int(row["label"]), row["class_name"], row["image_id"], str(img_p)

def detect_label_noise():
    print(f"\n=======================================================")
    print(f"[*] RUNNING CONFIDENT LEARNING & NOISE DETECTION (5-FOLD OOF)")
    print(f"=======================================================")
    
    manifest_csv = PROCESSED_DIR / "manifest.csv"
    if not manifest_csv.exists():
        print("[!] manifest.csv not found.")
        return
        
    all_rows = []
    with open(manifest_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["split"] in ["train", "validation"]:
                all_rows.append(r)
                
    print(f"[*] Auditing {len(all_rows)} training/validation samples across classes...")
    
    labels = [int(r["label"]) for r in all_rows]
    classes = sorted(list(set(r["class_name"] for r in all_rows)))
    num_classes = len(classes)
    
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_predictions = [None] * len(all_rows)
    oof_probs = [None] * len(all_rows)
    
    for fold, (train_idx, val_idx) in enumerate(skf.split(all_rows, labels)):
        print(f"\n[*] Evaluating Fold {fold + 1}/5 ({len(train_idx)} train, {len(val_idx)} val)...")
        train_sub = InferredSkinDataset([all_rows[i] for i in train_idx])
        val_sub = InferredSkinDataset([all_rows[i] for i in val_idx])
        
        train_loader = DataLoader(train_sub, batch_size=24, shuffle=True)
        val_loader = DataLoader(val_sub, batch_size=24, shuffle=False)
        
        model = SkinClassifier(architecture="mobilenet_v3_small", num_classes=num_classes, pretrained=True).to(DEVICE)
        model.unfreeze_backbone()
        criterion = nn.CrossEntropyLoss(label_smoothing=0.05)
        optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
        
        # Train for 6 fast epochs per fold
        for ep in range(1, 7):
            model.train()
            for imgs, lbls, _, _, _ in train_loader:
                imgs, lbls = imgs.to(DEVICE), lbls.to(DEVICE)
                optimizer.zero_grad()
                loss = criterion(model(imgs), lbls)
                loss.backward()
                optimizer.step()
                
        # Out-of-fold inference
        model.eval()

        # Collect OOF
        with torch.no_grad():
            cur_idx = 0
            for imgs, lbls, _, _, _ in val_loader:
                imgs = imgs.to(DEVICE)
                logits = model(imgs)
                probs = torch.softmax(logits, dim=1).cpu().numpy()
                preds = np.argmax(probs, axis=1)
                for b in range(len(preds)):
                    sample_global_idx = val_idx[cur_idx]
                    oof_predictions[sample_global_idx] = preds[b]
                    oof_probs[sample_global_idx] = probs[b]
                    cur_idx += 1

    # Calculate confident learning scores
    suspect_samples = []
    for idx, r in enumerate(all_rows):
        true_lbl = int(r["label"])
        pred_lbl = oof_predictions[idx]
        probs = oof_probs[idx]
        
        if probs is None:
            continue
            
        self_conf = float(probs[true_lbl])
        pred_conf = float(probs[pred_lbl])
        margin = pred_conf - self_conf
        
        # If model strongly disagrees with assigned label
        if pred_lbl != true_lbl and margin > 0.20:
            suspect_samples.append({
                "image_id": r["image_id"],
                "file_path": r["file_path"],
                "true_class": r["class_name"],
                "predicted_class": classes[pred_lbl],
                "self_confidence": round(self_conf * 100.0, 2),
                "predicted_confidence": round(pred_conf * 100.0, 2),
                "margin": round(margin * 100.0, 2),
                "patient_id": r.get("patient_id", "N/A"),
                "source_dataset": r.get("source_dataset", "N/A")
            })

    suspect_samples.sort(key=lambda x: x["margin"], reverse=True)
    out_json = REPORTS_DIR / "suspect_labels.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(suspect_samples, f, indent=2)
        
    print(f"\n[+] Confident learning identified {len(suspect_samples)} suspect/borderline labels.")
    print(f"[+] Suspect list saved to {out_json}")
    
    # Generate Contact Sheet of Suspect Images
    if suspect_samples:
        top_k = min(24, len(suspect_samples))
        cols = 4
        rows = (top_k + cols - 1) // cols
        card_w, card_h = 220, 220
        header_h = 50
        gw = cols * (card_w + 12) + 20
        gh = rows * (card_h + header_h + 12) + 60
        canvas = Image.new("RGB", (gw, gh), color=(18, 22, 32))
        draw = ImageDraw.Draw(canvas)
        draw.text((20, 16), "SkinSense AI — Suspect / Borderline Labels Audit Grid (Confident Learning)", fill=(255, 255, 255))
        draw.text((20, 36), "Samples where out-of-fold prediction strongly contradicts assigned label", fill=(160, 174, 192))
        
        for s_idx in range(top_k):
            item = suspect_samples[s_idx]
            c = s_idx % cols
            r = s_idx // cols
            x = 20 + c * (card_w + 12)
            y = 60 + r * (card_h + header_h + 12)
            
            full_path = PROJECT_ROOT / "data" / item["file_path"]
            try:
                img = Image.open(full_path).convert("RGB").resize((card_w, card_h))
                canvas.paste(img, (x, y + header_h))
            except Exception:
                pass
                
            draw.rectangle([x, y, x + card_w, y + header_h], fill=(30, 36, 50))
            draw.text((x + 6, y + 4), f"Assigned: {item['true_class'].upper()}", fill=(231, 76, 60))
            draw.text((x + 6, y + 20), f"OOF Pred: {item['predicted_class'].upper()} ({item['predicted_confidence']}%)", fill=(46, 204, 113))
            draw.text((x + 6, y + 36), f"Margin: +{item['margin']}% | {item['source_dataset'][:14]}", fill=(180, 180, 180))
            
        sheet_out = REPORTS_DIR / "suspect_noisy_labels_contact_sheet.png"
        canvas.save(sheet_out, quality=95)
        print(f"[+] Suspect labels contact sheet saved to {sheet_out}")

if __name__ == "__main__":
    detect_label_noise()
