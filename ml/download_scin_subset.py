"""
SkinSense AI - SCIN Image Downloader
Downloads images for selected cases from Google Cloud Storage dx-scin-public-data.
"""
import os
import csv
import io
import time
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCIN_RAW_DIR = PROJECT_ROOT / "data" / "raw" / "scin"
SCIN_IMAGES_DIR = SCIN_RAW_DIR / "images"
SCIN_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

BASE_GCS_URL = "https://storage.googleapis.com/dx-scin-public-data/"
USER_AGENT = "SkinSense-AI/3.0 (contact@skinsense.ai)"

def download_single_image(rel_path: str) -> bool:
    clean_path = rel_path.replace("\\", "/").strip()
    filename = Path(clean_path).name
    dest = SCIN_IMAGES_DIR / filename
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    
    url = BASE_GCS_URL + clean_path
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = resp.read()
                if len(data) > 1000:
                    with open(dest, "wb") as f:
                        f.write(data)
                    return True
        except Exception as e:
            time.sleep(0.5)
    return False

def download_scin_target_images(max_per_condition: int = 40):
    cases_file = SCIN_RAW_DIR / "scin_cases.csv"
    labels_file = SCIN_RAW_DIR / "scin_labels.csv"
    
    if not cases_file.exists() or not labels_file.exists():
        print("[!] SCIN cases/labels CSVs not found in data/raw/scin.")
        return
        
    print("[*] Loading SCIN metadata...")
    cases = {}
    with open(cases_file, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cases[row["case_id"]] = row
            
    condition_cases = {
        "acne": [], "eczema": [], "pigmentation": [],
        "fungal": [], "psoriasis": [], "rosacea": []
    }
    
    with open(labels_file, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cid = row.get("case_id")
            if cid not in cases:
                continue
            c_row = cases[cid]
            lbl_str = (row.get("weighted_skin_condition_label", "") + " " + row.get("dermatologist_skin_condition_on_label_name", "")).lower()
            imgs = [c_row[k] for k in ["image_1_path", "image_2_path", "image_3_path"] if c_row.get(k)]
            if not imgs:
                continue
                
            fitz = c_row.get("fitzpatrick_skin_type", "UNKNOWN")
            
            if "psoriasis" in lbl_str:
                condition_cases["psoriasis"].append((cid, imgs, fitz))
            elif "rosacea" in lbl_str:
                condition_cases["rosacea"].append((cid, imgs, fitz))
            elif any(k in lbl_str for k in ["acne", "comedones"]):
                condition_cases["acne"].append((cid, imgs, fitz))
            elif any(k in lbl_str for k in ["eczema", "atopic dermatitis", "contact dermatitis"]):
                condition_cases["eczema"].append((cid, imgs, fitz))
            elif any(k in lbl_str for k in ["tinea", "fungal", "candidiasis"]):
                condition_cases["fungal"].append((cid, imgs, fitz))
            elif any(k in lbl_str for k in ["melasma", "hyperpigmentation", "lentigo"]):
                condition_cases["pigmentation"].append((cid, imgs, fitz))

    images_to_download = []
    selected_manifest = []
    
    for cond, items in condition_cases.items():
        selected = items[:max_per_condition]
        print(f"  Selecting {len(selected)} cases for {cond} (out of {len(items)} available)")
        for cid, imgs, fitz in selected:
            for img_rel in imgs:
                images_to_download.append(img_rel)
                selected_manifest.append({
                    "case_id": cid,
                    "condition": cond,
                    "fitzpatrick": fitz,
                    "image_path": img_rel,
                    "local_filename": Path(img_rel).name
                })
                
    # Save selection manifest
    manifest_out = SCIN_RAW_DIR / "downloaded_scin_manifest.json"
    import json
    with open(manifest_out, "w", encoding="utf-8") as f:
        json.dump(selected_manifest, f, indent=2)
        
    print(f"[*] Starting download of {len(images_to_download)} images using ThreadPoolExecutor...")
    downloaded = 0
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = {executor.submit(download_single_image, p): p for p in images_to_download}
        for future in as_completed(futures):
            if future.result():
                downloaded += 1
                if downloaded % 20 == 0 or downloaded == len(images_to_download):
                    print(f"  Downloaded {downloaded}/{len(images_to_download)} images...")
                    
    print(f"[+] Download complete: {downloaded}/{len(images_to_download)} images successfully stored in {SCIN_IMAGES_DIR}")

if __name__ == "__main__":
    download_scin_target_images(max_per_condition=35)
