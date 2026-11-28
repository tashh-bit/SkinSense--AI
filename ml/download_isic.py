"""
SkinSense AI - ISIC Archive Image Downloader
Fetches verified dermatological lesion images via the official ISIC Archive API v2.
"""
import os
import sys
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
ISIC_DIR = RAW_DIR / "isic_archive"
ISIC_IMAGES_DIR = ISIC_DIR / "images"
ISIC_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = "SkinSense-AI/3.0 (academic-research@skinsense.ai)"
BASE_API = "https://api.isic-archive.com/api/v2/images/"

CATEGORIES_TO_FETCH = {
    # 1. Solar lentigo & benign pigment marks -> pigmentation
    "solar lentigo": {"target_dir": RAW_DIR / "pigmentation", "limit": 60, "prefix": "ISIC_PIG"},
    # 2. Seborrheic keratosis / dermatofibroma / nevi -> other (Out-of-Distribution / Lesion check)
    "seborrheic keratosis": {"target_dir": RAW_DIR / "other", "limit": 40, "prefix": "ISIC_SK"},
    "dermatofibroma": {"target_dir": RAW_DIR / "other", "limit": 40, "prefix": "ISIC_DF"},
}

def fetch_category_images(diagnosis: str, config: dict):
    target_dir = config["target_dir"]
    target_dir.mkdir(parents=True, exist_ok=True)
    limit = config["limit"]
    prefix = config["prefix"]

    query = f'diagnosis:"{diagnosis}"'
    encoded_query = urllib.parse.quote(query)
    url = f"{BASE_API}?query={encoded_query}&limit={limit}"

    print(f"[*] Querying ISIC Archive for diagnosis: '{diagnosis}' (limit={limit})...")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[!] Failed to fetch metadata for '{diagnosis}': {e}")
        return 0

    results = data.get("results", [])
    print(f"  -> Found {len(results)} images for '{diagnosis}' (total matching: {data.get('count', 0)})")

    downloaded = 0
    for item in results:
        isic_id = item.get("isic_id")
        if not isic_id:
            continue

        filename = f"{prefix}_{isic_id}.jpg"
        dest_path = target_dir / filename
        archive_dest = ISIC_IMAGES_DIR / f"{isic_id}.jpg"

        if dest_path.exists() and dest_path.stat().st_size > 2000:
            downloaded += 1
            continue

        # Use thumbnail (which is 256x256 or 512x512, perfect for CNN input)
        thumb_url = f"{BASE_API}{isic_id}/thumbnail"
        thumb_req = urllib.request.Request(thumb_url, headers={"User-Agent": USER_AGENT})

        for attempt in range(3):
            try:
                with urllib.request.urlopen(thumb_req, timeout=12) as img_resp:
                    img_bytes = img_resp.read()
                    if len(img_bytes) > 1000:
                        with open(dest_path, "wb") as f:
                            f.write(img_bytes)
                        with open(archive_dest, "wb") as f:
                            f.write(img_bytes)
                        downloaded += 1
                        break
            except Exception as e:
                time.sleep(0.5)

    print(f"  [+] Successfully acquired {downloaded} images for '{diagnosis}' -> {target_dir.name}")
    return downloaded

def main():
    print("=" * 70)
    print("SKINSENSE AI — ISIC ARCHIVE DATASET ACQUISITION")
    print(f"Source: {BASE_API} (Open Academic / CC-BY)")
    print("=" * 70)

    total = 0
    for diagnosis, config in CATEGORIES_TO_FETCH.items():
        count = fetch_category_images(diagnosis, config)
        total += count

    print(f"\n[+] Total ISIC images ready: {total}")

if __name__ == "__main__":
    main()

