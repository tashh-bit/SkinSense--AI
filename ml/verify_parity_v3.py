"""
SkinSense AI - Inference Pipeline Parity Verification Suite (Step 8)
Proves that the standalone model evaluation loop and the live backend /api/analyze pipeline
yield identical predictions matching to 4 decimal places across all target classes.
"""
import sys
import io
import json
from pathlib import Path

import numpy as np
import torch
import torchvision.transforms as T
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    CLASSES, CLASS_DISPLAY_NAMES, IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD,
    MODELS_V3_DIR, DEVICE
)
from ml.model import get_model
from app.services.inference_service import ClinicalInferenceService


def run_parity_test():
    print(f"\n=======================================================")
    print(f"[*] RUNNING NUMERICAL PARITY TEST (train.py vs /api/analyze)")
    print(f"=======================================================")

    v3_ckpt_path = MODELS_V3_DIR / "best_model.pt"
    if not v3_ckpt_path.exists():
        print(f"[!] Error: {v3_ckpt_path} does not exist yet. Train model first.")
        return False

    ckpt = torch.load(v3_ckpt_path, map_location=DEVICE, weights_only=False)
    architecture = ckpt["architecture"]
    classes = ckpt["classes"]
    temperature = float(ckpt.get("temperature", 1.0))

    # 1. Standalone Eval Model
    standalone_model = get_model(architecture=architecture, num_classes=len(classes), pretrained=False)
    standalone_model.load_state_dict(ckpt["model_state_dict"])
    standalone_model.to(DEVICE)
    standalone_model.eval()

    eval_transform = T.Compose([
        T.Resize(IMAGE_SIZE, interpolation=T.InterpolationMode.BICUBIC),
        T.ToTensor(),
        T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
    ])

    # 2. Live Backend Service Instance
    backend_service = ClinicalInferenceService()
    backend_service.load_model(v3_ckpt_path)

    # 3. Select 5 test images across different classes
    manifest_path = PROJECT_ROOT / "data" / "processed" / "manifest.csv"
    import pandas as pd
    df = pd.read_csv(manifest_path)
    test_df = df[df["split"] == "test"]

    chosen_samples = []
    seen_classes = set()
    for _, row in test_df.iterrows():
        c = row["class_name"]
        if c not in seen_classes and len(chosen_samples) < 5:
            img_p = PROJECT_ROOT / "data" / row["file_path"]
            if img_p.exists():
                chosen_samples.append((img_p, c, row["image_id"]))
                seen_classes.add(c)

    print(f"[*] Selected {len(chosen_samples)} test images for parity auditing:")
    for p, c, img_id in chosen_samples:
        print(f"  - {img_id:<32} (Condition: {c})")

    # 4. Compare across all 5 test images
    all_matched = True
    max_delta = 0.0

    print(f"\n| Image ID | Class | Eval Loop Prob | Backend Prob | Delta | Match (<0.0001) |")
    print(f"|:---|:---|:---:|:---:|:---:|:---:|")

    for img_p, true_c, img_id in chosen_samples:
        with Image.open(img_p) as raw_img:
            img_rgb = raw_img.convert("RGB")

            # --- Routine A: Standalone Eval Loop ---
            inp = eval_transform(img_rgb).unsqueeze(0).to(DEVICE)
            with torch.no_grad():
                logits = standalone_model(inp)
                scaled_logits = logits / temperature
                eval_probs = torch.softmax(scaled_logits, dim=1).squeeze(0).cpu().numpy()

            # --- Routine B: Backend Service Pipeline (use_tta=False) ---
            backend_res = backend_service.predict(img_rgb, use_tta=False)
            backend_probs_dict = backend_res["class_probabilities"]

            # Compare every class
            for i, c_name in enumerate(classes):
                p_eval = float(eval_probs[i])
                p_back = float(backend_probs_dict[c_name])
                delta = abs(p_eval - p_back)
                if delta > max_delta:
                    max_delta = delta

                # Threshold: 4 decimal places precision (0.0001)
                is_match = delta <= 0.0001
                if not is_match:
                    all_matched = False

                if c_name == true_c or delta > 0.0001:
                    print(f"| {img_id[:16]} | {c_name:<12} | {p_eval:.4f} | {p_back:.4f} | {delta:.6f} | {'PASS' if is_match else 'FAIL'} |")

    print(f"\n[*] Maximum observed delta across all evaluations: {max_delta:.6f}")
    if all_matched:
        print(f"[+] PARITY VERIFICATION PASSED: Live backend strictly matches evaluation pipeline to 4 decimal places!")
        return True
    else:
        print(f"[!] PARITY VERIFICATION FAILED: Discrepancy observed greater than 0.0001.")
        return False


if __name__ == "__main__":
    success = run_parity_test()
    sys.exit(0 if success else 1)
