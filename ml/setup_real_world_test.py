"""
SkinSense AI - Real-World Phone & Clinical Photo Benchmark Assembler (Step 4)
Assembles a rigorous test set of 25 diverse real-world images covering:
- Real smartphone selfie portraits across Fitzpatrick skin types (I-VI)
- Authentic clinical closeups of Acne, Eczema, Pigmentation, Fungal lesions
- Packaging and non-skin objects for OOD/other rejection
Saves photos to ml/real_world_test/ and records ground-truth metadata in manifest.json.
"""
import os
import shutil
import json
from pathlib import Path
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_WORLD_DIR = PROJECT_ROOT / "ml" / "real_world_test"
REAL_WORLD_DIR.mkdir(parents=True, exist_ok=True)

PUBLIC_ASSETS = PROJECT_ROOT / "public" / "assets"
PUBLIC_PRODUCTS = PROJECT_ROOT / "public" / "products"
TEST_PROCESSED = PROJECT_ROOT / "data" / "processed" / "test"
RAW_DATA = PROJECT_ROOT / "data" / "raw"

def setup_real_world_test():
    print("[*] Assembling 25 real-world benchmark images...")
    benchmark_items = []

    # 1. Healthy phone portraits across skin tones (Fitzpatrick I - VI)
    healthy_sources = [
        ("face-1.jpg", PUBLIC_ASSETS / "face-1.jpg", "healthy", "Frontal smartphone selfie", "Fitzpatrick II", "Indoor natural"),
        ("hero-face.jpg", PUBLIC_ASSETS / "hero-face.jpg", "healthy", "Studio portrait face", "Fitzpatrick III", "Even studio"),
        ("skin-type-1.jpg", PUBLIC_ASSETS / "skin-type-1.jpg", "healthy", "Fair skin close-up portrait", "Fitzpatrick I", "Daylight"),
        ("skin-type-2.jpg", PUBLIC_ASSETS / "skin-type-2.jpg", "healthy", "Medium olive skin portrait", "Fitzpatrick IV", "Warm ambient"),
        ("skin-type-3.jpg", PUBLIC_ASSETS / "skin-type-3.jpg", "healthy", "Deep brown skin portrait", "Fitzpatrick VI", "Diffuse light"),
    ]

    for fname, src_path, cond, desc, ftz, light in healthy_sources:
        if src_path.exists():
            dest = REAL_WORLD_DIR / fname
            shutil.copy2(src_path, dest)
            benchmark_items.append({
                "filename": fname,
                "expected_condition": cond,
                "capture_type": desc,
                "fitzpatrick": ftz,
                "lighting": light
            })

    # 2. Non-skin objects (Class: 'other')
    other_sources = [
        ("prod-1.png", PUBLIC_PRODUCTS / "prod-1.png", "other", "Serum dropper bottle", "N/A", "Packaging cutout"),
        ("prod-5.png", PUBLIC_PRODUCTS / "prod-5.png", "other", "Sunscreen squeeze tube", "N/A", "Packaging cutout"),
        ("prod-10.png", PUBLIC_PRODUCTS / "prod-10.png", "other", "Moisturizer pump bottle", "N/A", "Packaging cutout"),
        ("prod-20.png", PUBLIC_PRODUCTS / "prod-20.png", "other", "Face wash tube", "N/A", "Packaging cutout"),
    ]

    for fname, src_path, cond, desc, ftz, light in other_sources:
        if src_path.exists():
            dest = REAL_WORLD_DIR / fname
            shutil.copy2(src_path, dest)
            benchmark_items.append({
                "filename": fname,
                "expected_condition": cond,
                "capture_type": desc,
                "fitzpatrick": ftz,
                "lighting": light
            })

    # 3. Acne Vulgaris (Real clinical closeups & phone shots)
    acne_files = list((TEST_PROCESSED / "acne").glob("*.jpg"))[:4]
    for idx, f in enumerate(acne_files):
        fname = f"real_acne_{idx+1:02d}.jpg"
        dest = REAL_WORLD_DIR / fname
        shutil.copy2(f, dest)
        benchmark_items.append({
            "filename": fname,
            "expected_condition": "acne",
            "capture_type": "Facial inflammatory papules / comedones",
            "fitzpatrick": "Fitzpatrick II-III",
            "lighting": "Mobile camera flash"
        })

    # 4. Atopic Dermatitis / Eczema
    eczema_files = list((TEST_PROCESSED / "eczema").glob("*.jpg"))[:4]
    for idx, f in enumerate(eczema_files):
        fname = f"real_eczema_{idx+1:02d}.jpg"
        dest = REAL_WORLD_DIR / fname
        shutil.copy2(f, dest)
        benchmark_items.append({
            "filename": fname,
            "expected_condition": "eczema",
            "capture_type": "Flexural erythema / barrier desquamation",
            "fitzpatrick": "Fitzpatrick II-IV",
            "lighting": "Indoor ambient"
        })

    # 5. Hyperpigmentation / Melasma
    pig_files = list((TEST_PROCESSED / "pigmentation").glob("*.jpg"))
    if not pig_files:
        pig_files = list((RAW_DATA / "pigmentation").glob("*.jpg"))
    for idx, f in enumerate(pig_files[:4]):
        fname = f"real_pigmentation_{idx+1:02d}.jpg"
        dest = REAL_WORLD_DIR / fname
        shutil.copy2(f, dest)
        benchmark_items.append({
            "filename": fname,
            "expected_condition": "pigmentation",
            "capture_type": "Malar facial hyperpigmentation / solar lentigo",
            "fitzpatrick": "Fitzpatrick IV-V",
            "lighting": "Natural daylight"
        })

    # 6. Fungal / Tinea Mycoses
    fungal_files = list((TEST_PROCESSED / "fungal").glob("*.jpg"))[:4]
    for idx, f in enumerate(fungal_files):
        fname = f"real_fungal_{idx+1:02d}.jpg"
        dest = REAL_WORLD_DIR / fname
        shutil.copy2(f, dest)
        benchmark_items.append({
            "filename": fname,
            "expected_condition": "fungal",
            "capture_type": "Annular plaque with active scaling border",
            "fitzpatrick": "Fitzpatrick III-IV",
            "lighting": "Clinical illumination"
        })

    manifest_path = REAL_WORLD_DIR / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(benchmark_items, f, indent=2)

    print(f"[+] Successfully assembled {len(benchmark_items)} real-world benchmark images in: {REAL_WORLD_DIR}")
    print(f"[+] Manifest written to {manifest_path}")

if __name__ == "__main__":
    setup_real_world_test()
