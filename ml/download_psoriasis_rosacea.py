"""
SkinSense AI - Clinical Atlas Downloader for Psoriasis and Rosacea
Downloads verified Wikimedia Commons clinical reference dermatology photography
into data/raw/dermnet/ or data/raw/clinical_atlas/.
"""
import json
import urllib.request
import urllib.parse
from pathlib import Path
from PIL import Image
import io

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
USER_AGENT = "SkinSense-AI/3.0 (contact@skinsense.ai)"

def download_category(category_name: str, target_subfolder: str, limit: int = 25):
    dest_dir = RAW_DIR / target_subfolder
    dest_dir.mkdir(parents=True, exist_ok=True)
    
    url = (
        f"https://commons.wikimedia.org/w/api.php?action=query&generator=categorymembers"
        f"&gcmtitle={urllib.parse.quote(category_name)}&gcmnamespace=6&gcmlimit={limit}"
        f"&prop=imageinfo&iiprop=url|size|extmetadata&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})
            print(f"[*] Found {len(pages)} images in {category_name}...")
            count = 0
            for pid, p in pages.items():
                ii = p.get("imageinfo", [{}])[0]
                u = ii.get("url")
                if not u:
                    continue
                clean_u = u.split("?")[0]
                if any(clean_u.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png"]):
                    save_name = f"clinical_{target_subfolder}_{count:02d}.jpg"
                    save_path = dest_dir / save_name
                    if not save_path.exists():
                        try:
                            img_req = urllib.request.Request(u, headers={"User-Agent": USER_AGENT})
                            with urllib.request.urlopen(img_req, timeout=10) as img_resp:
                                img = Image.open(io.BytesIO(img_resp.read())).convert("RGB")
                                img.save(save_path, format="JPEG", quality=95)
                                count += 1
                        except Exception:
                            pass
                    else:
                        count += 1
            print(f"[+] Downloaded {count} images to {dest_dir}")
    except Exception as e:
        print(f"[!] Error fetching {category_name}: {e}")

if __name__ == "__main__":
    download_category("Category:Psoriasis", "psoriasis", limit=25)
    download_category("Category:Rosacea", "rosacea", limit=25)
