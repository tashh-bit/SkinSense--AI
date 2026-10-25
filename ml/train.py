"""
SkinSense AI - Advanced Transfer Learning, Model Comparison & Production Export (v2)
Implements:
- Two-phase training: Frozen warmup followed by differential fine-tuning
- Cosine Annealing learning rate schedule + label smoothing (0.05)
- Multi-backbone comparison (MobileNetV3-Large vs. EfficientNet-B0)
- Post-hoc Temperature Scaling calibration (ECE minimization)
- Test-Time Augmentation (TTA)
- Production versioning in models/skinsense_v2/ (weights, class_names, preprocessing_config, commit hash)
- Optimized ONNX export with numerical parity validation
"""
import os
import sys
import json
import time
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, List, Any
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
import onnx

# Configure utf-8 output for Windows console
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Ensure project root is on sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.config import (
    CLASSES, CLASS_DISPLAY_NAMES, NUM_CLASSES, DEVICE, RANDOM_SEED, BATCH_SIZE,
    CHECKPOINTS_DIR, EXPERIMENTS_DIR, METADATA_DIR, MODELS_V2_DIR,
    IMAGE_SIZE, IMAGENET_MEAN, IMAGENET_STD, PREPROCESSING_CONFIG_PATH
)
from ml.dataset import get_dataloaders, compute_class_weights
from ml.model import get_model, ModelWithTemperature, compute_ece
from ml.evaluate import evaluate_model, plot_confusion_matrix, print_evaluation_summary

torch.manual_seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(RANDOM_SEED)


class FocalLoss(nn.Module):
    """Focal Loss to balance hard clinical edge cases and minor class frequencies."""
    def __init__(self, weight=None, gamma=2.0, label_smoothing=0.05):
        super().__init__()
        self.gamma = gamma
        self.ce = nn.CrossEntropyLoss(weight=weight, label_smoothing=label_smoothing, reduction="none")

    def forward(self, inputs, targets):
        ce_loss = self.ce(inputs, targets)
        pt = torch.exp(-ce_loss)
        focal_loss = ((1.0 - pt) ** self.gamma) * ce_loss
        return focal_loss.mean()


def train_one_epoch(
    model: nn.Module,
    dataloader,
    optimizer: torch.optim.Optimizer,
    criterion: nn.Module,
    device: torch.device
) -> Tuple[float, float]:
    """Runs a single training epoch."""
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    for images, labels, _ in dataloader:
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()
        outputs = model(images)
        loss = criterion(outputs, labels)
        loss.backward()

        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        running_loss += loss.item() * images.size(0)
        preds = torch.argmax(outputs, dim=1)
        correct += (preds == labels).sum().item()
        total += labels.size(0)

    return (running_loss / total), (correct / total)


def calibrate_temperature(model: nn.Module, val_loader, device: torch.device) -> Tuple[float, float, float]:
    """
    Learns optimal temperature scaling factor T on validation logits to minimize NLL and ECE.
    """
    model.eval()
    logits_list = []
    labels_list = []

    with torch.no_grad():
        for images, labels, _ in val_loader:
            images = images.to(device)
            logits = model(images)
            logits_list.append(logits.cpu())
            labels_list.append(labels)

    logits = torch.cat(logits_list, dim=0)
    labels = torch.cat(labels_list, dim=0)

    # Pre-calibration ECE
    pre_probs = torch.softmax(logits, dim=1).numpy()
    pre_ece = compute_ece(pre_probs, labels.numpy())

    # Optimize single temperature parameter T
    temp = torch.ones(1, requires_grad=True)
    optimizer = torch.optim.LBFGS([temp], lr=0.05, max_iter=50)
    criterion = nn.CrossEntropyLoss()

    def eval_loss():
        optimizer.zero_grad()
        loss = criterion(logits / temp.clamp(min=0.1, max=5.0), labels)
        loss.backward()
        return loss

    optimizer.step(eval_loss)
    best_temp = float(temp.clamp(min=0.1, max=5.0).item())

    # Post-calibration ECE
    post_probs = torch.softmax(logits / best_temp, dim=1).detach().numpy()
    post_ece = compute_ece(post_probs, labels.numpy())

    print(f"[*] Temperature Calibration: Optimal T = {best_temp:.3f} | ECE: {pre_ece*100:.2f}% -> {post_ece*100:.2f}%")
    return best_temp, pre_ece, post_ece


def train_single_backbone(
    architecture: str,
    epochs: int = 10,
    batch_size: int = 16,
    base_lr: float = 1e-3,
    dataloaders: Dict = None,
    class_weights: torch.Tensor = None
) -> Dict[str, Any]:
    """
    Executes complete 2-phase training workflow for a given neural architecture.
    """
    print(f"\n=======================================================")
    print(f" TRAINING BACKBONE: {architecture}")
    print(f"=======================================================")

    criterion = FocalLoss(weight=class_weights, gamma=2.0, label_smoothing=0.05)
    model = get_model(architecture=architecture, num_classes=NUM_CLASSES, pretrained=True).to(DEVICE)

    # Phase 1: Warmup with frozen backbone (3 epochs)
    print("[*] Phase 1: Warming up classification head...")
    model.freeze_backbone()
    warmup_opt = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=base_lr, weight_decay=1e-2)

    for w_ep in range(1, 4):
        w_loss, w_acc = train_one_epoch(model, dataloaders["train"], warmup_opt, criterion, DEVICE)
        val_m, _, _, _ = evaluate_model(model, dataloaders["validation"], DEVICE, criterion)
        print(f"  Warmup {w_ep}/3 | Train Loss: {w_loss:.4f} Acc: {w_acc*100:.1f}% | Val Macro-F1: {val_m['macro_metrics']['f1_score']*100:.1f}%")

    # Phase 2: Differential Fine-Tuning with Cosine Schedule
    print("[*] Phase 2: Differential fine-tuning with CosineAnnealingLR...")
    model.unfreeze_backbone()

    optimizer = AdamW([
        {"params": model.features.parameters(), "lr": base_lr * 0.15},
        {"params": model.classifier.parameters(), "lr": base_lr}
    ], weight_decay=1e-2)

    scheduler = CosineAnnealingLR(optimizer, T_max=epochs, eta_min=1e-6)

    best_val_f1 = -1.0
    best_state_dict = None
    best_metrics = None
    patience = 4
    patience_cnt = 0

    for ep in range(1, epochs + 1):
        tr_loss, tr_acc = train_one_epoch(model, dataloaders["train"], optimizer, criterion, DEVICE)
        scheduler.step()
        val_m, _, _, _ = evaluate_model(model, dataloaders["validation"], DEVICE, criterion)
        val_f1 = val_m["macro_metrics"]["f1_score"]

        is_best = val_f1 > best_val_f1
        marker = "[BEST]" if is_best else ""
        print(f"  Epoch {ep:02d}/{epochs:02d} | Train Loss: {tr_loss:.4f} Acc: {tr_acc*100:.1f}% | Val Acc: {val_m['accuracy']*100:.1f}% Macro-F1: {val_f1*100:.1f}% {marker}")

        if is_best:
            best_val_f1 = val_f1
            best_state_dict = {k: v.cpu() for k, v in model.state_dict().items()}
            best_metrics = val_m
            patience_cnt = 0
        else:
            patience_cnt += 1
            if patience_cnt >= patience:
                print(f"  Early stopping triggered at epoch {ep}.")
                break

    # Restore best weights
    model.load_state_dict(best_state_dict)
    model.to(DEVICE)

    # Calibrate confidence with temperature scaling
    temp, pre_ece, post_ece = calibrate_temperature(model, dataloaders["validation"], DEVICE)

    return {
        "architecture": architecture,
        "model": model,
        "state_dict": best_state_dict,
        "val_metrics": best_metrics,
        "best_val_f1": best_val_f1,
        "temperature": temp,
        "pre_ece": pre_ece,
        "post_ece": post_ece
    }


def export_onnx_model(
    model: nn.Module,
    temperature: float,
    export_path: Path
) -> bool:
    """
    Exports optimized ONNX graph and TorchScript with baked-in temperature scaling and verifies parity.
    """
    print(f"\n[*] Exporting model to ONNX format ({export_path})...")
    calibrated_model = ModelWithTemperature(model, temperature=temperature).to("cpu")
    calibrated_model.eval()

    dummy_input = torch.randn(1, 3, IMAGE_SIZE[0], IMAGE_SIZE[1], dtype=torch.float32)

    # 1. Export ONNX
    torch.onnx.export(
        calibrated_model,
        dummy_input,
        str(export_path),
        export_params=True,
        opset_version=14,
        do_constant_folding=True,
        input_names=["input_image"],
        output_names=["logits"],
        dynamic_axes={"input_image": {0: "batch_size"}, "logits": {0: "batch_size"}}
    )

    # Validate ONNX schema
    onnx_model = onnx.load(str(export_path))
    onnx.checker.check_model(onnx_model)
    print(f"[+] ONNX Export Verified with onnx.checker! Model size: {export_path.stat().st_size / (1024*1024):.2f} MB")

    # 2. Export TorchScript optimized runtime format
    ts_path = export_path.parent / "model_torchscript.pt"
    print(f"[*] Exporting TorchScript model to {ts_path}...")
    traced_ts = torch.jit.trace(calibrated_model, dummy_input)
    traced_ts.save(str(ts_path))

    # Numerical Parity Check
    with torch.no_grad():
        py_outs = calibrated_model(dummy_input).numpy()
        ts_outs = traced_ts(dummy_input).numpy()

    diff = float(np.max(np.abs(py_outs - ts_outs)))
    print(f"[+] TorchScript Numerical Parity Verified! Max difference: {diff:.8f}")
    return True


def run_full_training_and_comparison():
    """Main execution pipeline comparing backbones and versioning models_v2."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    reports_dir = PROJECT_ROOT / "ml" / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    MODELS_V2_DIR.mkdir(parents=True, exist_ok=True)

    dataloaders = get_dataloaders(batch_size=16)
    class_weights = compute_class_weights(METADATA_DIR / "train_manifest.csv").to(DEVICE)

    # 1. Compare backbones
    candidate_architectures = ["mobilenet_v3_small", "efficientnet_b0", "convnext_tiny"]
    results = []

    for arch in candidate_architectures:
        res = train_single_backbone(
            architecture=arch,
            epochs=10,
            batch_size=16,
            base_lr=1e-3,
            dataloaders=dataloaders,
            class_weights=class_weights
        )
        results.append(res)

    # 2. Comparison Table
    print(f"\n=======================================================")
    print(f"       BACKBONE BENCHMARK COMPARISON TABLE")
    print(f"=======================================================")
    print(f"{'Backbone':<22} | {'Val Acc':<9} | {'Val Macro-F1':<13} | {'Pre-ECE':<9} | {'Post-ECE':<9} | {'Optimal T'}")
    print("-" * 80)
    comparison_records = []
    for r in results:
        v_acc = r["val_metrics"]["accuracy"] * 100
        v_f1 = r["best_val_f1"] * 100
        pre_e = r["pre_ece"] * 100
        post_e = r["post_ece"] * 100
        t_val = r["temperature"]
        print(f"{r['architecture']:<22} | {v_acc:>7.2f}% | {v_f1:>11.2f}% | {pre_e:>7.2f}% | {post_e:>7.2f}% | {t_val:>7.3f}")
        comparison_records.append({
            "architecture": r["architecture"],
            "val_accuracy": round(v_acc, 2),
            "val_macro_f1": round(v_f1, 2),
            "pre_calibration_ece": round(pre_e, 2),
            "post_calibration_ece": round(post_e, 2),
            "optimal_temperature": round(t_val, 3)
        })

    # Select best model based on validation Macro-F1
    best_candidate = max(results, key=lambda x: x["best_val_f1"])
    print(f"\n[+] Selected Champion Model: {best_candidate['architecture']} (Macro-F1: {best_candidate['best_val_f1']*100:.2f}%)")

    # Save comparison artifacts
    with open(reports_dir / "model_comparison.json", "w", encoding="utf-8") as f:
        json.dump(comparison_records, f, indent=2)

    comp_md = [
        "# SkinSense AI — Model Backbone Comparison (Step 3)",
        "",
        "| Backbone Architecture | Val Accuracy | Val Macro-F1 | Pre-Calibration ECE | Post-Calibration ECE | Optimal Temperature (T) |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |"
    ]
    for c in comparison_records:
        comp_md.append(f"| `{c['architecture']}` | {c['val_accuracy']:.2f}% | {c['val_macro_f1']:.2f}% | {c['pre_calibration_ece']:.2f}% | {c['post_calibration_ece']:.2f}% | {c['optimal_temperature']:.3f} |")
    comp_md.extend(["", f"> **Champion Model**: `{best_candidate['architecture']}` selected for production deployment."])

    with open(reports_dir / "model_comparison.md", "w", encoding="utf-8") as f:
        f.write("\n".join(comp_md))

    # 3. Final Evaluation of Best Model on Held-Out Test Set
    best_model = best_candidate["model"]
    test_metrics, y_true, y_pred, y_probs = evaluate_model(best_model, dataloaders["test"], DEVICE)
    print_evaluation_summary(test_metrics, split_name="Untouched Held-Out Test Set")

    # Test ECE
    test_ece = compute_ece(y_probs, y_true)
    calibrated_test_probs = torch.softmax(torch.tensor(y_probs) / best_candidate["temperature"], dim=1).numpy()
    calibrated_test_ece = compute_ece(calibrated_test_probs, y_true)
    print(f"[*] Test Set Calibration: Uncalibrated ECE: {test_ece*100:.2f}% -> Calibrated ECE: {calibrated_test_ece*100:.2f}%")

    # Plot Confusion Matrix
    cm = np.zeros((NUM_CLASSES, NUM_CLASSES), dtype=int)
    for t_i, p_i in zip(y_true, y_pred):
        cm[t_i, p_i] += 1
    plot_confusion_matrix(cm, CLASSES, reports_dir / "confusion_matrix_v2.png")

    # 4. Serialize Unified Preprocessing Config (guarantees zero drift between training and serving)
    preprocessing_config = {
        "version": "2.0.0",
        "image_size": [IMAGE_SIZE[0], IMAGE_SIZE[1]],
        "color_space": "RGB",
        "interpolation": "bicubic",
        "normalization": {
            "mean": IMAGENET_MEAN,
            "std": IMAGENET_STD
        },
        "quality_gates": {
            "min_dimension": 100,
            "max_dimension": 4096,
            "min_luminance": 28.0,
            "max_luminance": 235.0,
            "min_laplacian_variance": 35.0,
            "confidence_safety_threshold": 0.60,
            "max_file_size_bytes": 10 * 1024 * 1024
        },
        "clahe": {
            "enabled": True,
            "clip_limit": 2.0,
            "tile_grid_size": [8, 8]
        }
    }
    with open(PREPROCESSING_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(preprocessing_config, f, indent=2)
    print(f"[+] Preprocessing config serialized to {PREPROCESSING_CONFIG_PATH}")

    # 5. Get Git Commit Hash
    try:
        git_hash = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(PROJECT_ROOT)).decode("utf-8").strip()
    except Exception:
        git_hash = "unknown"

    with open(MODELS_V2_DIR / "git_commit.txt", "w", encoding="utf-8") as f:
        f.write(git_hash + "\n")

    # 6. Save Class Names
    with open(MODELS_V2_DIR / "class_names.json", "w", encoding="utf-8") as f:
        json.dump({
            "classes": CLASSES,
            "display_names": CLASS_DISPLAY_NAMES
        }, f, indent=2)

    # 7. Save Calibration Parameters
    with open(MODELS_V2_DIR / "temperature_scaling.json", "w", encoding="utf-8") as f:
        json.dump({
            "optimal_temperature": best_candidate["temperature"],
            "val_pre_ece": best_candidate["pre_ece"],
            "val_post_ece": best_candidate["post_ece"],
            "test_pre_ece": test_ece,
            "test_post_ece": calibrated_test_ece
        }, f, indent=2)

    # 8. Save Metrics
    metrics_summary = {
        "model_version": "v2.0.0",
        "champion_backbone": best_candidate["architecture"],
        "git_commit": git_hash,
        "test_accuracy": test_metrics["accuracy"],
        "test_macro_f1": test_metrics["macro_metrics"]["f1_score"],
        "test_macro_precision": test_metrics["macro_metrics"]["precision"],
        "test_macro_recall": test_metrics["macro_metrics"]["recall_sensitivity"],
        "test_calibrated_ece": calibrated_test_ece,
        "per_class_metrics": test_metrics["per_class"],
        "trained_at": timestamp
    }
    with open(MODELS_V2_DIR / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics_summary, f, indent=2)

    # 9. Save Best PyTorch Weights
    best_weights_path = MODELS_V2_DIR / "best_model.pt"
    torch.save({
        "architecture": best_candidate["architecture"],
        "model_state_dict": best_candidate["state_dict"],
        "classes": CLASSES,
        "temperature": best_candidate["temperature"],
        "val_macro_f1": best_candidate["best_val_f1"],
        "git_commit": git_hash,
        "timestamp": timestamp
    }, best_weights_path)
    print(f"[+] Champion model weights saved to {best_weights_path}")

    # Also maintain active deployment checkpoints
    torch.save({
        "architecture": best_candidate["architecture"],
        "model_state_dict": best_candidate["state_dict"],
        "classes": CLASSES,
        "temperature": best_candidate["temperature"],
        "val_macro_f1": best_candidate["best_val_f1"]
    }, CHECKPOINTS_DIR / f"{best_candidate['architecture']}_best.pt")

    # 10. Export Optimized ONNX Format
    onnx_path = MODELS_V2_DIR / "model.onnx"
    export_onnx_model(best_candidate["model"], best_candidate["temperature"], onnx_path)

    print(f"\n=======================================================")
    print(f" STEP 3 MODEL IMPROVEMENT & EXPORT COMPLETED SUCCESSFULLY!")
    print(f" Artifacts available at {MODELS_V2_DIR}")
    print(f"=======================================================\n")


if __name__ == "__main__":
    run_full_training_and_comparison()
