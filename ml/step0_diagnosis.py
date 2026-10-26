"""
SkinSense AI - STEP 0: PROVE WHY THE RESULTS ARE RANDOM
Diagnoses:
1. Frontend & backend fake/simulated results, Math.random, canvas color heuristics, fallback analysis
2. Model weights file existence, file size, class list, and loud failure when missing
3. Determinism test: Runs 10 images twice and verifies exact numerical matching
4. Class order and preprocessing config parity between training and inference
5. Class balance count and generation of 5-sample-per-class contact sheet
"""
import sys
import os
import json
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import torch
import torchvision.transforms as T
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.services.inference_service import inference_service
from ml.config import (
    MODELS_V2_DIR, PREPROCESSING_CONFIG_PATH, CLASSES, CLASS_DISPLAY_NAMES,
    TRAIN_DIR, VAL_DIR, TEST_DIR, IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD
)

def run_step0_diagnosis():
    print("=" * 70)
    print(" SKINSENSE AI - STEP 0 DIAGNOSIS REPORT")
    print("=" * 70)
    
    findings = {}

    # -------------------------------------------------------------
    # 1. SEARCH FOR FAKE / SIMULATED RESULTS & FALLBACKS
    # -------------------------------------------------------------
    print("\n--- [Item 1] Frontend & Backend Fake/Simulated Results Audit ---")
    fake_sources = []
    
    # Check CameraCapture.tsx
    cam_file = ROOT_DIR / "src" / "components" / "camera" / "CameraCapture.tsx"
    if cam_file.exists():
        content = cam_file.read_text(encoding="utf-8")
        if "Math.random()" in content and "pseudoScore" in content:
            fake_sources.append({
                "file": "src/components/camera/CameraCapture.tsx",
                "lines": "286-292",
                "type": "Math.random() live telemetry condition picker",
                "snippet": "const pseudoScore = Math.floor(78 + Math.random() * 12); const chosen = conditions[Math.floor(Math.random() * conditions.length)];"
            })
            
    # Check analyzer.ts
    analyzer_file = ROOT_DIR / "src" / "lib" / "analyzer.ts"
    if analyzer_file.exists():
        content = analyzer_file.read_text(encoding="utf-8")
        if "fallbackAnalysis" in content:
            fake_sources.append({
                "file": "src/lib/analyzer.ts",
                "lines": "350-380",
                "type": "Hardcoded fallbackAnalysis() with fake score (82) and fake condition ('dryness')",
                "snippet": "overallScore: 82, detectedCondition: 'dryness', confidence: 91"
            })
        if "analyzeSkinImage" in content and "rednessCount" in content:
            fake_sources.append({
                "file": "src/lib/analyzer.ts",
                "lines": "4-106",
                "type": "Client-side canvas pixel heuristic fallback (color channel counting instead of neural model)",
                "snippet": "if (redRatio > 0.44 && r > g * 1.15) rednessCount++;"
            })

    print(f"Found {len(fake_sources)} fake/simulated result sources in codebase:")
    for src in fake_sources:
        print(f"  [!] {src['file']} ({src['lines']}): {src['type']}")
    findings["fake_sources"] = fake_sources

    # -------------------------------------------------------------
    # 2. CHECK WEIGHTS FILE EXISTENCE & LOAD VERIFICATION
    # -------------------------------------------------------------
    print("\n--- [Item 2] Model Weights File Existence & Startup Load ---")
    ckpt_path = MODELS_V2_DIR / "best_model.pt"
    if not ckpt_path.exists():
        raise FileNotFoundError(f"CRITICAL: Weights file {ckpt_path} does not exist! Startup cannot proceed.")
    
    file_size_mb = ckpt_path.stat().st_size / (1024 * 1024)
    print(f"  [+] Checkpoint path: {ckpt_path}")
    print(f"  [+] File size: {file_size_mb:.2f} MB")
    
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    loaded_arch = ckpt.get("architecture", "unknown")
    loaded_classes = ckpt.get("classes", [])
    print(f"  [+] Loaded Architecture: '{loaded_arch}'")
    print(f"  [+] Class List ({len(loaded_classes)}): {loaded_classes}")
    print(f"  [+] Checkpoint Keys: {list(ckpt.keys())}")
    
    findings["model_path"] = str(ckpt_path)
    findings["model_size_mb"] = round(file_size_mb, 2)
    findings["architecture"] = loaded_arch
    findings["classes"] = loaded_classes

    # -------------------------------------------------------------
    # 3. DETERMINISM AUDIT: RUN 10 IMAGES TWICE
    # -------------------------------------------------------------
    print("\n--- [Item 3] Determinism Verification (Run 10 Images Twice) ---")
    inference_service.load_model(ckpt_path)
    
    test_images = list((ROOT_DIR / "data" / "processed" / "test").rglob("*.jpg"))[:10]
    if not test_images:
        test_images = list((ROOT_DIR / "public" / "assets").glob("*.jpg"))[:10]
        
    print(f"Running repeat inference on {len(test_images)} authentic images...")
    determinism_results = []
    discrepancy_count = 0
    
    for p in test_images:
        r1 = inference_service.predict(p, use_tta=True)
        r2 = inference_service.predict(p, use_tta=True)
        
        c1, c2 = r1["condition_id"], r2["condition_id"]
        conf1, conf2 = r1["calibrated_confidence"], r2["calibrated_confidence"]
        
        diff = abs(conf1 - conf2)
        match = (c1 == c2 and diff < 1e-4)
        if not match:
            discrepancy_count += 1
            print(f"  [X] DISCREPANCY on {p.name}: Run1={c1}({conf1}%) vs Run2={c2}({conf2}%)")
        else:
            print(f"  [+] Match {p.name}: {c1} ({conf1}%) | Diff={diff:.6f}")
            
        determinism_results.append({
            "image": p.name,
            "pred1": c1,
            "pred2": c2,
            "conf1": conf1,
            "conf2": conf2,
            "diff": round(diff, 6),
            "match": match
        })
        
    print(f"Total non-deterministic discrepancies: {discrepancy_count} / {len(test_images)}")
    findings["discrepancy_count"] = discrepancy_count

    # -------------------------------------------------------------
    # 4. CLASS ORDER & PREPROCESSING CONFIG PARITY
    # -------------------------------------------------------------
    print("\n--- [Item 4] Class Order & Preprocessing Parity Check ---")
    class_names_path = MODELS_V2_DIR / "class_names.json"
    with open(class_names_path, "r") as f:
        cn_json = json.load(f)
    json_classes = cn_json.get("classes", [])

    with open(PREPROCESSING_CONFIG_PATH, "r") as f:
        prep_config = json.load(f)
        
    print(f"  [+] Training Config Classes:   {CLASSES}")
    print(f"  [+] class_names.json Classes:  {json_classes}")
    print(f"  [+] Checkpoint Classes:        {loaded_classes}")
    
    classes_match = (CLASSES == json_classes == loaded_classes)
    print(f"  [+] Classes Identical & Ordered: {classes_match}")
    
    print(f"  [+] Preprocessing Image Size:  {prep_config.get('image_size')}")
    print(f"  [+] Color Space:               {prep_config.get('color_space')}")
    print(f"  [+] Normalization Mean:        {prep_config.get('normalization', {}).get('mean')}")
    print(f"  [+] Normalization Std:         {prep_config.get('normalization', {}).get('std')}")
    
    findings["classes_match"] = classes_match
    findings["preprocessing_config"] = prep_config

    # -------------------------------------------------------------
    # 5. CLASS COUNTS & 5-SAMPLE CONTACT SHEET PER CLASS
    # -------------------------------------------------------------
    print("\n--- [Item 5] Class Balance Counts & Contact Sheet Generation ---")
    splits = {"train": TRAIN_DIR, "validation": VAL_DIR, "test": TEST_DIR}
    class_counts = {cls: {"train": 0, "validation": 0, "test": 0, "total": 0} for cls in CLASSES}
    
    for split_name, split_dir in splits.items():
        if split_dir.exists():
            for cls in CLASSES:
                c_dir = split_dir / cls
                if c_dir.exists():
                    cnt = len(list(c_dir.glob("*.jpg")) + list(c_dir.glob("*.png")))
                    class_counts[cls][split_name] = cnt
                    class_counts[cls]["total"] += cnt

    print("\nClass Distribution Table:")
    print(f"{'Class':<15} | {'Train':<8} | {'Val':<8} | {'Test':<8} | {'Total':<8}")
    print("-" * 55)
    for cls in CLASSES:
        print(f"{cls:<15} | {class_counts[cls]['train']:<8} | {class_counts[cls]['validation']:<8} | {class_counts[cls]['test']:<8} | {class_counts[cls]['total']:<8}")

    # Generate 5-Sample Contact Sheet
    print("\nGenerating 5-sample per class contact sheet...")
    sample_images = {}
    for cls in CLASSES:
        sample_images[cls] = []
        for split_dir in [TRAIN_DIR, VAL_DIR, TEST_DIR]:
            c_dir = split_dir / cls
            if c_dir.exists():
                for img_p in list(c_dir.glob("*.jpg")) + list(c_dir.glob("*.png")):
                    if len(sample_images[cls]) < 5:
                        sample_images[cls].append(img_p)

    # Grid: 6 rows (classes) x 5 columns (samples)
    thumb_w, thumb_h = 160, 160
    header_w = 180
    grid_img = Image.new("RGB", (header_w + 5 * thumb_w, len(CLASSES) * thumb_h), color=(245, 243, 238))
    draw = ImageDraw.Draw(grid_img)

    for row_idx, cls in enumerate(CLASSES):
        # Draw label on left column
        y_pos = row_idx * thumb_h
        draw.text((15, y_pos + 60), f"{cls.upper()}\n({CLASS_DISPLAY_NAMES.get(cls, cls)[:16]})", fill=(40, 30, 25))
        
        # Draw 5 thumbnails
        for col_idx, img_p in enumerate(sample_images[cls]):
            try:
                im = Image.open(img_p).convert("RGB")
                im = im.resize((thumb_w - 8, thumb_h - 8), Image.Resampling.BILINEAR)
                x_pos = header_w + col_idx * thumb_w + 4
                grid_img.paste(im, (x_pos, y_pos + 4))
                draw.rectangle([x_pos, y_pos + 4, x_pos + thumb_w - 8, y_pos + thumb_h - 8], outline=(200, 190, 180))
            except Exception as e:
                print(f"Error pasting sample {img_p}: {e}")

    reports_dir = ROOT_DIR / "ml" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    contact_sheet_path = reports_dir / "class_samples_contact_sheet.png"
    grid_img.save(contact_sheet_path)
    print(f"  [+] Contact sheet saved to {contact_sheet_path}")
    
    findings["class_counts"] = class_counts
    findings["contact_sheet_path"] = str(contact_sheet_path)
    
    # Save JSON diagnosis
    diag_out_path = reports_dir / "step0_diagnosis.json"
    with open(diag_out_path, "w") as f:
        json.dump(findings, f, indent=2)
    print(f"  [+] Step 0 Diagnosis JSON saved to {diag_out_path}")
    print("\n[+] STEP 0 DIAGNOSIS COMPLETED SUCCESSFULLY!")

if __name__ == "__main__":
    run_step0_diagnosis()
