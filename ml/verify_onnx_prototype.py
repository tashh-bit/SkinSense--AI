"""
Isolated ONNX Prototype & Parity Verification for SkinSense AI (Render Free 512MB Tier).
Uses OpenCV DNN (cv2.dnn.readNetFromONNX) so zero PyTorch or onnxruntime DLLs are needed.
Does NOT modify any existing production model or inference_service.py.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "models" / "skinsense_v3"
ONNX_PATH = MODEL_DIR / "model.onnx"
PT_PATH = MODEL_DIR / "best_model.pt"


def preprocess_numpy(img_path: Path, size: int = 224) -> np.ndarray:
    """Exact NumPy/Pillow equivalent of Resize(256) -> CenterCrop(224) -> ToTensor -> ImageNet Normalize."""
    img = Image.open(img_path).convert("RGB")
    w, h = img.size
    if w < h:
        new_w = 256
        new_h = int(round(h * 256 / w))
    else:
        new_h = 256
        new_w = int(round(w * 256 / h))
    img = img.resize((new_w, new_h), Image.Resampling.BILINEAR)

    left = (new_w - size) // 2
    top = (new_h - size) // 2
    img = img.crop((left, top, left + size, top + size))

    arr = np.asarray(img, dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    arr = (arr - mean) / std
    return np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)


def softmax(logits: np.ndarray) -> np.ndarray:
    e = np.exp(logits - np.max(logits, axis=-1, keepdims=True))
    return e / np.sum(e, axis=-1, keepdims=True)


def run_parity_check():
    import torch
    import torchvision.transforms as T

    sys.path.insert(0, str(ROOT))
    from ml.model import get_model

    class_names = json.loads((MODEL_DIR / "class_names.json").read_text(encoding="utf-8"))
    temp_data = json.loads((MODEL_DIR / "temperature_scaling.json").read_text(encoding="utf-8"))
    temperature = float(temp_data["optimal_temperature"])

    print("=== 1. ONNX Model Inspection ===", flush=True)
    print(f"ONNX Path : {ONNX_PATH} ({ONNX_PATH.stat().st_size / 1048576:.2f} MB)", flush=True)
    print(f"Classes   : {class_names}", flush=True)
    print(f"Temp (T)  : {temperature:.6f}", flush=True)

    net = cv2.dnn.readNetFromONNX(str(ONNX_PATH))

    ckpt = torch.load(PT_PATH, map_location="cpu", weights_only=False)
    arch = ckpt.get("architecture") or ckpt.get("arch") or "efficientnet_b0"
    pt_model = get_model(architecture=arch, num_classes=len(class_names), pretrained=False)
    pt_model.load_state_dict(ckpt["model_state_dict"])
    pt_model.eval()

    pt_transform = T.Compose([
        T.Resize(256),
        T.CenterCrop(224),
        T.ToTensor(),
        T.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    test_images = [
        ROOT / "public" / "samples" / "acne.jpg",
        ROOT / "public" / "samples" / "eczema.jpg",
        ROOT / "public" / "samples" / "healthy.jpg",
        ROOT / "public" / "samples" / "pigmentation.jpg",
        ROOT / "public" / "samples" / "psoriasis.jpg",
        ROOT / "public" / "samples" / "rosacea.jpg",
        ROOT / "ml" / "real_world_test" / "real_acne_01.jpg",
    ]
    test_images = [p for p in test_images if p.exists()]

    print(f"\n=== 2. PyTorch vs ONNX (cv2.dnn) Parity ({len(test_images)} Representative Images) ===", flush=True)
    all_match = True
    max_logit_err = 0.0
    max_prob_err = 0.0

    for img_path in test_images:
        np_input = preprocess_numpy(img_path)
        pt_input = pt_transform(Image.open(img_path).convert("RGB")).unsqueeze(0)

        with torch.no_grad():
            pt_logits = pt_model(pt_input).numpy()[0]

        net.setInput(np_input)
        ort_logits = net.forward()[0]

        pt_probs = softmax(pt_logits / temperature)
        ort_probs = softmax(ort_logits / temperature)

        pt_cls = class_names[int(np.argmax(pt_probs))]
        ort_cls = class_names[int(np.argmax(ort_probs))]
        logit_diff = float(np.max(np.abs(pt_logits - ort_logits)))
        prob_diff = float(np.max(np.abs(pt_probs - ort_probs)))

        max_logit_err = max(max_logit_err, logit_diff)
        max_prob_err = max(max_prob_err, prob_diff)
        if pt_cls != ort_cls:
            all_match = False

        print(
            f"  {img_path.name:20s} | PT={pt_cls:12s} ({pt_probs.max()*100:5.2f}%) "
            f"| ONNX={ort_cls:12s} ({ort_probs.max()*100:5.2f}%) "
            f"| max_logit_diff={logit_diff:.2e} | max_prob_diff={prob_diff:.2e}",
            flush=True,
        )

    print(
        f"Parity Summary: all_classes_match={all_match}, max_logit_diff={max_logit_err:.2e}, max_prob_diff={max_prob_err:.2e}",
        flush=True,
    )


def measure_onnx_only_subprocess():
    """Runs an isolated child process that ONLY imports FastAPI/CV2/NumPy/PIL/Matplotlib (NO PyTorch) and measures RAM & timing."""
    code = r'''
import os, sys, time, json, subprocess, numpy as np
from PIL import Image
import cv2
import matplotlib.cm as cm
from fastapi import FastAPI

app = FastAPI()
net = cv2.dnn.readNetFromONNX("models/skinsense_v3/model.onnx")

img = Image.open("public/samples/acne.jpg").convert("RGB").resize((224, 224))
arr = (np.asarray(img, dtype=np.float32) / 255.0 - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32)
x = np.transpose(arr, (2, 0, 1))[None, ...].astype(np.float32)

# Single forward pass timing
t0 = time.perf_counter()
net.setInput(x)
logits = net.forward()[0]
t_infer_ms = (time.perf_counter() - t0) * 1000

# Sequential 5x5 occlusion sensitivity (batch_size=1, ultra-low RAM for 512MB tier)
t1 = time.perf_counter()
grid, patch = 5, 44
target_cls = int(np.argmax(logits))
saliency = np.zeros((grid, grid), dtype=np.float32)
for r in range(grid):
    for c in range(grid):
        occ = x.copy()
        occ[0, :, r*patch:(r+1)*patch, c*patch:(c+1)*patch] = 0.0
        net.setInput(occ)
        occ_logits = net.forward()[0]
        saliency[r, c] = max(0.0, float(logits[target_cls] - occ_logits[target_cls]))
saliency = cv2.resize(saliency, (224, 224), interpolation=cv2.INTER_CUBIC)
t_occ_ms = (time.perf_counter() - t1) * 1000

ps = subprocess.check_output(
    ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()} | Select-Object WorkingSet64, PeakWorkingSet64, PrivateMemorySize64 | ConvertTo-Json)"],
    text=True
)
mem = json.loads(ps)
print(f"ONNX_INFER_MS={t_infer_ms:.1f}")
print(f"ONNX_OCCLUSION_7x7_MS={t_occ_ms:.1f}")
print(f"ONNX_WORKING_SET_MB={mem['WorkingSet64']/1048576:.1f}")
print(f"ONNX_PEAK_WORKING_SET_MB={mem['PeakWorkingSet64']/1048576:.1f}")
print(f"ONNX_PRIVATE_MB={mem['PrivateMemorySize64']/1048576:.1f}")
print("TORCH_IMPORTED=" + str("torch" in sys.modules))
'''
    print("\n=== 3. Isolated ONNX-Only Process (Zero PyTorch) RAM & Latency ===", flush=True)
    out = subprocess.check_output([sys.executable, "-c", code], cwd=str(ROOT), text=True)
    print(out.strip(), flush=True)


if __name__ == "__main__":
    run_parity_check()
    measure_onnx_only_subprocess()
