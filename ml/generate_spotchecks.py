"""
SkinSense AI - 30 Spot-Checks Per Class Contact Sheet Generator
Generates a comprehensive high-resolution visual contact sheet displaying
30 randomly selected clinical samples per class across train/val/test splits.
Saves the artifact to ml/reports/spotcheck_contact_sheet.png.
"""
import os
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORTS_DIR = PROJECT_ROOT / "ml" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = ["acne", "eczema", "pigmentation", "fungal", "healthy", "other"]
CLASS_TITLES = {
    "acne": "Acne Vulgaris",
    "eczema": "Atopic Dermatitis / Eczema",
    "pigmentation": "Hyperpigmentation & Melasma",
    "fungal": "Superficial Fungal / Tinea",
    "healthy": "Balanced & Healthy Skin",
    "other": "Out-of-Distribution / Non-Skin"
}

def generate_spotcheck_sheet():
    print("[*] Generating 30 spot-checks per class contact sheet...")
    samples_per_class = 30
    thumb_w, thumb_h = 100, 100
    label_h = 24
    row_header_w = 200
    
    total_cols = samples_per_class
    total_rows = len(CLASSES)
    
    canvas_w = row_header_w + (total_cols * thumb_w) + 20
    canvas_h = 80 + (total_rows * (thumb_h + label_h + 10)) + 40
    
    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(20, 24, 33))
    draw = ImageDraw.Draw(canvas)
    
    # Header
    draw.text((30, 20), "SkinSense AI — Dataset Clinical Spot-Check Audit (30 Samples Per Class)", fill=(255, 255, 255))
    draw.text((30, 48), "Stratified Inspection Across 6 Target Classes (Train / Val / Test Splits)", fill=(160, 174, 192))
    
    y_offset = 80
    random.seed(42)
    
    for row_idx, cls in enumerate(CLASSES):
        # Gather all images for this class across splits
        cls_images = []
        for split in ["train", "validation", "test"]:
            split_dir = PROCESSED_DIR / split / cls
            if split_dir.exists():
                for img_path in split_dir.glob("*.jpg"):
                    cls_images.append((img_path, split))
        
        random.shuffle(cls_images)
        selected = cls_images[:samples_per_class]
        
        # Draw row header
        draw.text((30, y_offset + 35), CLASS_TITLES.get(cls, cls), fill=(240, 240, 240))
        draw.text((30, y_offset + 55), f"Total Available: {len(cls_images)}", fill=(140, 150, 165))
        
        # Draw thumbnails
        for col_idx, (img_path, split) in enumerate(selected):
            x = row_header_w + (col_idx * thumb_w)
            y = y_offset
            
            try:
                img = Image.open(img_path).convert("RGB")
                img = img.resize((thumb_w - 4, thumb_h - 4), Image.Resampling.BILINEAR)
                canvas.paste(img, (x + 2, y + 2))
                
                # Split badge color
                badge_color = (46, 204, 113) if split == "train" else ((52, 152, 219) if split == "validation" else (231, 76, 60))
                draw.rectangle([x + 2, y + thumb_h - 2, x + thumb_w - 2, y + thumb_h + label_h - 4], fill=(30, 35, 48))
                draw.text((x + 8, y + thumb_h + 2), split[:3].upper(), fill=badge_color)
            except Exception as e:
                draw.rectangle([x + 2, y + 2, x + thumb_w - 2, y + thumb_h - 2], fill=(60, 60, 60))
                draw.text((x + 10, y + 40), "ERR", fill=(255, 100, 100))
        
        y_offset += thumb_h + label_h + 10

    output_path = REPORTS_DIR / "spotcheck_contact_sheet.png"
    canvas.save(output_path, quality=95)
    print(f"[+] Spot-check contact sheet successfully saved to: {output_path} ({canvas_w}x{canvas_h} px)")

if __name__ == "__main__":
    generate_spotcheck_sheet()
