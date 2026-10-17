"""
SkinSense AI - Model Training & Experiment Tracking Pipeline
Implements two-phase transfer learning, early stopping, LR scheduling,
checkpoint saving, and full experiment metadata tracking.
"""
import os
import sys
import json
import time
import argparse
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, List
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import ReduceLROnPlateau

# Configure utf-8 output for Windows console
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from ml.config import (
    CLASSES, NUM_CLASSES, DEVICE, RANDOM_SEED, BATCH_SIZE, EPOCHS, PATIENCE,
    CHECKPOINTS_DIR, EXPERIMENTS_DIR, METADATA_DIR
)
from ml.dataset import get_dataloaders, compute_class_weights
from ml.model import get_model
from ml.evaluate import evaluate_model, plot_confusion_matrix, print_evaluation_summary

# Set reproducible random seeds
torch.manual_seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(RANDOM_SEED)


class FocalLoss(nn.Module):
    """Focal Loss to address class imbalance and hard clinical edge cases."""
    def __init__(self, weight=None, gamma=2.0, label_smoothing=0.05):
        super().__init__()
        self.weight = weight
        self.gamma = gamma
        self.ce = nn.CrossEntropyLoss(weight=weight, label_smoothing=label_smoothing, reduction="none")

    def forward(self, inputs, targets):
        ce_loss = self.ce(inputs, targets)
        pt = torch.exp(-ce_loss)
        focal_loss = ((1 - pt) ** self.gamma) * ce_loss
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

        # Gradient clipping for numerical stability
        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
        optimizer.step()

        running_loss += loss.item() * images.size(0)
        preds = torch.argmax(outputs, dim=1)
        correct += (preds == labels).sum().item()
        total += labels.size(0)

    epoch_loss = running_loss / total
    epoch_acc = correct / total
    return epoch_loss, epoch_acc


def run_experiment(
    architecture: str = "mobilenet_v3_small",
    epochs: int = EPOCHS,
    batch_size: int = BATCH_SIZE,
    learning_rate: float = 1e-3,
    use_focal_loss: bool = False,
    experiment_name: str = None
):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if not experiment_name:
        experiment_name = f"exp_{architecture}_{timestamp}"

    exp_dir = EXPERIMENTS_DIR / experiment_name
    exp_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=======================================================")
    print(f"       LAUNCHING SKINSENSE AI EXPERIMENT")
    print(f"=======================================================")
    print(f"Experiment Name:     {experiment_name}")
    print(f"Architecture:        {architecture}")
    print(f"Device:              {DEVICE}")
    print(f"Epochs:              {epochs}")
    print(f"Batch Size:          {batch_size}")
    print(f"Base Learning Rate:  {learning_rate}")
    print(f"Loss Function:       {'FocalLoss' if use_focal_loss else 'Weighted CrossEntropy'}")
    print(f"Output Directory:    {exp_dir}")
    print(f"=======================================================\n")

    # 1. Load DataLoaders & Class Weights
    dataloaders = get_dataloaders(batch_size=batch_size)
    class_weights = compute_class_weights(METADATA_DIR / "train_manifest.csv").to(DEVICE)
    print(f"[*] Class Weights (Inverse Frequency): {class_weights.cpu().numpy().round(3)}")

    # 2. Criterion Selection
    if use_focal_loss:
        criterion = FocalLoss(weight=class_weights, gamma=2.0, label_smoothing=0.05)
    else:
        criterion = nn.CrossEntropyLoss(weight=class_weights, label_smoothing=0.05)

    # 3. Model Initialization
    model = get_model(architecture=architecture, num_classes=NUM_CLASSES, pretrained=True).to(DEVICE)

    # 4. Phase 1: Train classification head with frozen backbone (Warmup)
    print("[*] Phase 1: Warmup - Training classification head with frozen backbone...")
    model.freeze_backbone()
    warmup_optimizer = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=learning_rate, weight_decay=1e-2)

    for warmup_epoch in range(1, 4):
        w_loss, w_acc = train_one_epoch(model, dataloaders["train"], warmup_optimizer, criterion, DEVICE)
        val_metrics, _, _, _ = evaluate_model(model, dataloaders["validation"], DEVICE, criterion)
        print(f"  Warmup Epoch {warmup_epoch}/3 - Train Loss: {w_loss:.4f} Acc: {w_acc*100:.1f}% | Val Loss: {val_metrics['loss']:.4f} Macro-F1: {val_metrics['macro_metrics']['f1_score']*100:.1f}%")

    # 5. Phase 2: End-to-End Fine-Tuning
    print("\n[*] Phase 2: Unfreezing full network for differential fine-tuning...")
    model.unfreeze_backbone()

    optimizer = AdamW([
        {"params": model.features.parameters(), "lr": learning_rate * 0.1},
        {"params": model.classifier.parameters(), "lr": learning_rate}
    ], weight_decay=1e-2)

    scheduler = ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=2, verbose=True, min_lr=1e-6
    )

    # Tracking records
    best_val_macro_f1 = -1.0
    best_epoch = 0
    patience_counter = 0
    history = []
    best_checkpoint_path = exp_dir / "best_model.pt"

    start_time = time.time()

    for epoch in range(1, epochs + 1):
        train_loss, train_acc = train_one_epoch(model, dataloaders["train"], optimizer, criterion, DEVICE)
        val_metrics, _, _, _ = evaluate_model(model, dataloaders["validation"], DEVICE, criterion)
        val_macro_f1 = val_metrics["macro_metrics"]["f1_score"]

        # Step LR scheduler based on validation macro F1
        scheduler.step(val_macro_f1)
        current_lr = optimizer.param_groups[-1]["lr"]

        history.append({
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 4),
            "val_loss": val_metrics["loss"],
            "val_acc": val_metrics["accuracy"],
            "val_macro_f1": val_macro_f1,
            "val_sensitivity": val_metrics["macro_metrics"]["recall_sensitivity"],
            "val_specificity": val_metrics["macro_metrics"]["specificity"],
            "lr": current_lr
        })

        is_best = val_macro_f1 > best_val_macro_f1
        marker = "[BEST]" if is_best else ""

        print(f"Epoch {epoch:02d}/{epochs:02d} - Train Loss: {train_loss:.4f} Acc: {train_acc*100:.1f}% | "
              f"Val Loss: {val_metrics['loss']:.4f} Acc: {val_metrics['accuracy']*100:.1f}% Macro-F1: {val_macro_f1*100:.1f}% {marker}")

        if is_best:
            best_val_macro_f1 = val_macro_f1
            best_epoch = epoch
            patience_counter = 0

            # Save best checkpoint
            torch.save({
                "epoch": epoch,
                "architecture": architecture,
                "model_state_dict": model.state_dict(),
                "val_macro_f1": val_macro_f1,
                "val_accuracy": val_metrics["accuracy"],
                "classes": CLASSES,
                "timestamp": timestamp
            }, best_checkpoint_path)

            # Also maintain active deployment checkpoint in models/checkpoints/
            active_ckpt_path = CHECKPOINTS_DIR / f"{architecture}_best.pt"
            torch.save({
                "architecture": architecture,
                "model_state_dict": model.state_dict(),
                "classes": CLASSES,
                "val_macro_f1": val_macro_f1
            }, active_ckpt_path)
        else:
            patience_counter += 1
            if patience_counter >= PATIENCE:
                print(f"[!] Early stopping triggered at epoch {epoch} (no validation improvement for {PATIENCE} epochs).")
                break

    training_time = round(time.time() - start_time, 2)
    print(f"\n[+] Training finished in {training_time}s. Best Epoch: {best_epoch} with Val Macro-F1: {best_val_macro_f1*100:.2f}%")

    # 6. Save Training History Log
    history_df = pd.DataFrame(history)
    history_csv = exp_dir / "training_log.csv"
    history_df.to_csv(history_csv, index=False)

    # 7. Final Evaluation on Held-Out Test Set using Best Checkpoint
    print("\n[*] Loading best checkpoint for rigorous evaluation on held-out TEST set...")
    checkpoint = torch.load(best_checkpoint_path, map_location=DEVICE, weights_only=False)
    model.load_state_dict(checkpoint["model_state_dict"])

    test_metrics, y_true, y_pred, _ = evaluate_model(model, dataloaders["test"], DEVICE, criterion)
    print_evaluation_summary(test_metrics, split_name="Held-Out Test Set")

    # 8. Save Confusion Matrix Plot & Metrics Summary
    cm_plot_path = exp_dir / "confusion_matrix.png"
    cm = evaluate_model(model, dataloaders["test"], DEVICE)[1]  # get y_true
    from sklearn.metrics import confusion_matrix
    cm_matrix = confusion_matrix(y_true, y_pred, labels=list(range(NUM_CLASSES)))
    plot_confusion_matrix(cm_matrix, CLASSES, cm_plot_path)

    # Save metrics JSON
    metrics_path = exp_dir / "metrics_summary.json"
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(test_metrics, f, indent=2)

    # 9. Experiment Master Metadata
    manifest_info = {}
    manifest_file = METADATA_DIR / "dataset_manifest.json"
    if manifest_file.exists():
        with open(manifest_file, "r") as mf:
            manifest_info = json.load(mf)

    metadata = {
        "experiment_name": experiment_name,
        "timestamp": timestamp,
        "architecture": architecture,
        "dataset_version": manifest_info.get("version", "1.0.0"),
        "total_images": manifest_info.get("split_summary", {}).get("total_images", 0),
        "class_distribution": manifest_info.get("class_distribution", {}),
        "hyperparameters": {
            "epochs": epochs,
            "best_epoch": best_epoch,
            "batch_size": batch_size,
            "learning_rate": learning_rate,
            "loss_function": "FocalLoss" if use_focal_loss else "WeightedCrossEntropy",
            "weight_decay": 1e-2,
            "patience": PATIENCE,
            "random_seed": RANDOM_SEED
        },
        "validation_score": {
            "best_macro_f1": round(float(best_val_macro_f1), 4),
            "best_epoch": best_epoch
        },
        "test_metrics": test_metrics,
        "training_duration_seconds": training_time,
        "checkpoint_file": str(best_checkpoint_path.name)
    }

    metadata_path = exp_dir / "experiment_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"[+] Full experiment metadata saved to {metadata_path}")

    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SkinSense Model Training & Experiment Runner")
    parser.add_argument("--architecture", type=str, default="mobilenet_v3_small", choices=["mobilenet_v3_small", "efficientnet_b0", "resnet18", "resnet34"])
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--focal-loss", action="store_true", help="Use Focal Loss instead of Weighted CE")
    parser.add_argument("--experiment-name", type=str, default=None)
    args = parser.parse_args()

    run_experiment(
        architecture=args.architecture,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        use_focal_loss=args.focal_loss,
        experiment_name=args.experiment_name
    )
