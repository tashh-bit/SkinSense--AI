"""
SkinSense AI - Comprehensive Clinical Evaluation Suite
Computes multi-dimensional performance metrics, sensitivity, specificity, per-class breakdown,
confusion matrices, and medical false negative analysis.
"""
from pathlib import Path
from typing import Dict, List, Tuple
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, roc_auc_score
)

from ml.config import (
    CLASSES, CLASS_DISPLAY_NAMES, NUM_CLASSES, DEVICE
)


def evaluate_model(
    model: nn.Module,
    dataloader: DataLoader,
    device: torch.device = DEVICE,
    criterion: nn.Module = None
) -> Tuple[Dict, np.ndarray, np.ndarray, np.ndarray]:
    """
    Evaluates model on dataloader.
    Returns:
        metrics_dict: Detailed multi-metric dictionary.
        y_true: Ground truth labels.
        y_pred: Predicted class labels.
        y_probs: Softmax probability distribution.
    """
    model.eval()
    all_targets = []
    all_preds = []
    all_probs = []
    total_loss = 0.0

    with torch.no_grad():
        for images, labels, _ in dataloader:
            images = images.to(device)
            labels = labels.to(device)

            logits = model(images)
            if criterion:
                loss = criterion(logits, labels)
                total_loss += loss.item() * images.size(0)

            probs = torch.softmax(logits, dim=1)
            preds = torch.argmax(probs, dim=1)

            all_targets.extend(labels.cpu().numpy())
            all_preds.extend(preds.cpu().numpy())
            all_probs.extend(probs.cpu().numpy())

    y_true = np.array(all_targets)
    y_pred = np.array(all_preds)
    y_probs = np.array(all_probs)
    n_samples = len(y_true)

    # 1. Primary Aggregate Metrics
    acc = accuracy_score(y_true, y_pred)
    macro_precision = precision_score(y_true, y_pred, average="macro", zero_division=0)
    macro_recall = recall_score(y_true, y_pred, average="macro", zero_division=0)
    macro_f1 = f1_score(y_true, y_pred, average="macro", zero_division=0)

    weighted_precision = precision_score(y_true, y_pred, average="weighted", zero_division=0)
    weighted_recall = recall_score(y_true, y_pred, average="weighted", zero_division=0)
    weighted_f1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)

    # Multiclass ROC-AUC (One-vs-Rest)
    try:
        roc_auc = roc_auc_score(y_true, y_probs, multi_class="ovr", average="macro")
    except Exception:
        roc_auc = None

    # 2. Confusion Matrix Calculation
    cm = confusion_matrix(y_true, y_pred, labels=list(range(NUM_CLASSES)))

    # 3. Per-Class Specificity & Sensitivity Analysis
    per_class_metrics = {}
    specificities = []

    for i, cls_name in enumerate(CLASSES):
        # Class-specific binary breakdown
        tp = cm[i, i]
        fn = cm[i, :].sum() - tp
        fp = cm[:, i].sum() - tp
        tn = cm.sum() - (tp + fp + fn)

        sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0  # Recall
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        f1 = 2 * (precision * sensitivity) / (precision + sensitivity) if (precision + sensitivity) > 0 else 0.0

        specificities.append(specificity)

        per_class_metrics[cls_name] = {
            "display_name": CLASS_DISPLAY_NAMES.get(cls_name, cls_name),
            "support": int(tp + fn),
            "true_positives": int(tp),
            "false_positives": int(fp),
            "false_negatives": int(fn),
            "true_negatives": int(tn),
            "sensitivity_recall": round(float(sensitivity), 4),
            "specificity": round(float(specificity), 4),
            "precision": round(float(precision), 4),
            "f1_score": round(float(f1), 4)
        }

    macro_specificity = np.mean(specificities)

    # 4. Clinical Safety Audit: False Negatives where Condition is misclassified as Healthy
    healthy_idx = CLASSES.index("healthy") if "healthy" in CLASSES else None
    critical_missed_cases = 0
    if healthy_idx is not None:
        for i in range(NUM_CLASSES):
            if i != healthy_idx:
                # Actual condition i predicted as healthy
                critical_missed_cases += int(cm[i, healthy_idx])

    avg_loss = total_loss / n_samples if criterion else 0.0

    metrics = {
        "samples": n_samples,
        "loss": round(avg_loss, 4),
        "accuracy": round(float(acc), 4),
        "macro_metrics": {
            "precision": round(float(macro_precision), 4),
            "recall_sensitivity": round(float(macro_recall), 4),
            "specificity": round(float(macro_specificity), 4),
            "f1_score": round(float(macro_f1), 4),
            "roc_auc_ovr": round(float(roc_auc), 4) if roc_auc else "N/A"
        },
        "weighted_metrics": {
            "precision": round(float(weighted_precision), 4),
            "recall": round(float(weighted_recall), 4),
            "f1_score": round(float(weighted_f1), 4)
        },
        "clinical_safety_audit": {
            "missed_pathology_classified_as_healthy": critical_missed_cases,
            "safety_assessment": "PASS" if critical_missed_cases == 0 else f"FLAGGED ({critical_missed_cases} false negatives)"
        },
        "per_class": per_class_metrics
    }

    return metrics, y_true, y_pred, y_probs


def plot_confusion_matrix(cm: np.ndarray, classes: List[str], save_path: Path):
    """Generates and saves visual confusion matrix plot."""
    fig, ax = plt.subplots(figsize=(7, 6))
    cax = ax.matshow(cm, cmap="YlOrBr")
    fig.colorbar(cax)

    ax.set_xticks(range(len(classes)))
    ax.set_yticks(range(len(classes)))
    ax.set_xticklabels(classes, rotation=45, ha="left", fontsize=9)
    ax.set_yticklabels(classes, fontsize=9)

    # Label counts
    for i in range(len(classes)):
        for j in range(len(classes)):
            color = "white" if cm[i, j] > (cm.max() / 2) else "black"
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color=color, fontweight="bold")

    plt.xlabel("Predicted Condition", fontsize=10, labelpad=10)
    plt.ylabel("Ground Truth Condition", fontsize=10)
    plt.title("SkinSense AI - Confusion Matrix", fontsize=12, pad=18)
    plt.tight_layout()
    plt.savefig(save_path, dpi=200)
    plt.close()


def print_evaluation_summary(metrics: Dict, split_name: str = "Test"):
    """Prints a clear, formatted clinical evaluation report to console."""
    print(f"\n=======================================================")
    print(f"       SKINSENSE AI CLINICAL EVALUATION REPORT ({split_name.upper()})")
    print(f"=======================================================")
    print(f"Total Evaluated Samples: {metrics['samples']}")
    print(f"Overall Accuracy:        {metrics['accuracy'] * 100:.2f}%")
    print(f"Macro Sensitivity/Recall:{metrics['macro_metrics']['recall_sensitivity'] * 100:.2f}%")
    print(f"Macro Specificity:       {metrics['macro_metrics']['specificity'] * 100:.2f}%")
    print(f"Macro Precision:         {metrics['macro_metrics']['precision'] * 100:.2f}%")
    print(f"Macro F1-Score:          {metrics['macro_metrics']['f1_score'] * 100:.2f}%")
    if metrics['macro_metrics']['roc_auc_ovr'] != "N/A":
        print(f"ROC-AUC (One-vs-Rest):   {metrics['macro_metrics']['roc_auc_ovr'] * 100:.2f}%")
    print(f"-------------------------------------------------------")
    print(f"Clinical Safety Audit (Missed Pathologies): {metrics['clinical_safety_audit']['safety_assessment']}")
    print(f"-------------------------------------------------------")
    print(f"{'Class':<14} | {'Sens/Rec':<8} | {'Spec':<8} | {'Prec':<8} | {'F1':<8} | {'Support'}")
    print(f"----------------------------------------------------------------------")
    for cls_name, p in metrics["per_class"].items():
        print(f"{cls_name:<14} | {p['sensitivity_recall']*100:>7.1f}% | {p['specificity']*100:>6.1f}% | {p['precision']*100:>6.1f}% | {p['f1_score']*100:>6.1f}% | {p['support']:>5}")
    print(f"=======================================================\n")
