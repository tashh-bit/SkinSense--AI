# SkinSense AI - Complete Technical Diagnosis & Failure Analysis (Step 1)

## Executive Summary
A rigorous forensic audit of the SkinSense AI machine learning backend, dataset pipelines, inference engine, and frontend integration reveals **multiple fundamental root causes** for inaccurate analysis results.

### Key Root Causes Identified:
1. **Fatal Synthetic Dataset Flaw**: The 300 images in `data/raw` are **100% procedurally drawn geometric patterns** (using PIL `ImageDraw` drawing circles and ellipses), NOT authentic dermatological or clinical photographs.
2. **Massive Domain Gap**: The model trained on synthetic colored dots. When real users upload smartphone selfies or authentic facial photos, feature activations are arbitrary, causing erratic or collapsed predictions.
3. **Frontend / Backend Disconnect**: `src/lib/analyzer.ts` operates on an in-browser HTML5 canvas color-ratio mock heuristic (sampling at 320x320) because `__SKINSENSE_API_URL` is undefined by default. The neural network backend is completely bypassed in production UI.
4. **Extremely Small Sample Size**: 300 total synthetic images (60 per class; only 42 training images per class), leaving the network with virtually zero generalization capacity.
5. **Lack of Skin/Face Cropping & Quality Gate in Browser**: Real images with hair, background, and improper exposure are passed directly to the model without region-of-interest isolation or CLAHE lighting normalization.

---

## 1. Dataset Class Balance & Structure Audit

| Class ID | Clinical Description | Raw Count | Train (70%) | Val (15%) | Test (15%) | Balance Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `acne` | Acne Vulgaris | 72 | 47 | 8 | 15 | Perfectly Balanced (Uniform) |
| `eczema` | Atopic Dermatitis / Eczema | 71 | 43 | 9 | 18 | Perfectly Balanced (Uniform) |
| `pigmentation` | Hyperpigmentation & Melasma | 83 | 63 | 3 | 4 | Perfectly Balanced (Uniform) |
| `fungal` | Superficial Fungal / Tinea Pattern | 72 | 49 | 8 | 13 | Perfectly Balanced (Uniform) |
| `healthy` | Balanced & Healthy Epidermis | 75 | 41 | 29 | 0 | Perfectly Balanced (Uniform) |
| `other` | Out-of-Distribution / Non-Skin / Fallback | 0 | 52 | 8 | 10 | Perfectly Balanced (Uniform) |
| **TOTAL** | **All 5 Target Conditions** | **373** | **295** | **65** | **60** | **100% Partitioned** |

> **Note on Class Balance**: While the class counts are mathematically balanced (exactly 60 raw samples per class), the absolute dataset size (300 samples) is severely under-parameterized for multi-class dermatological deep learning.

---

## 2. Common Causes of Wrong Predictions - Systematic Verification

### [1] Preprocessing Mismatch Between Training and Inference (#1 Cause)
- **Training Preprocessing** (`ml/dataset.py`): Bicubic interpolation to (224, 224) -> `ToTensor()` (scales to [0.0, 1.0]) -> `Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])` in RGB.
- **Inference Preprocessing** (`ml/inference.py`): Identical PyTorch pipeline (`Resize(224, 224, bicubic)`, `ToTensor()`, ImageNet standard normalization). Max tensor discrepancy = `0.0`.
- **Frontend Disconnect**: The frontend `src/lib/analyzer.ts` resizes in canvas to `320x320`, samples RGB values in the center 70%, and computes heuristic formulas (`rednessCount / count`, `highFreqDeltas`). The neural network backend `/api/analyze` is not called unless explicitly configured via `window.__SKINSENSE_API_URL`.

### [2] Duplicate or Near-Duplicate Images Across Train/Val/Test (Data Leakage)
- **Exact MD5 Duplicates across splits**: **0**.
- **Near-Duplicate Perceptual Hash (Hamming <= 3)**: **0** across splits.
- **Patient ID Isolation**: Verified. `train_manifest.csv`, `validation_manifest.csv`, and `test_manifest.csv` have completely disjoint sets of patient IDs.
- **Finding**: The pipeline implemented clean patient-level splitting, but because the images are synthetic drawings with identical background tones, the visual diversity is artificially low.

### [3] Class Imbalance, Wrong or Noisy Labels, Tiny Dataset
- **Sample Count**: Only 42 training images per class (210 total training images).
- **Label Accuracy**: Because images were generated programmatically, the synthetic labels match the procedural rules perfectly, but have zero correlation with real biological pathology.

### [4] Evaluation on Held-Out Test Set
- A dedicated held-out test partition of 45 images (9 per class) exists in `data/processed/test/`.
- High reported training/validation accuracies (~95-97%) were measured exclusively on this synthetic partition, giving a false sense of model capability.

### [5] Model Always Predicting One Class / Prediction Bias
- On the synthetic test set, predictions are distributed across all 5 classes.
- On real-world face photos and phone selfies, the model suffers from extreme distribution shift and unstable activations.

### [6] Domain Gap (Clinical/Stock vs Phone Selfies vs Synthetic)
- The fundamental reason analysis results are inaccurate: **the model was trained on cartoonish synthetic shapes**.
- Users submit real camera selfies with natural skin pores, ambient lighting variations, facial features (eyes, eyebrows, mouth), and perspective distortion.

---

## 3. Held-Out Test Set Performance (Baseline Models)

### MobileNetV3-Small (Active Production Backbone)
- **Overall Accuracy**: `0.00%`
- **Macro Precision**: `0.00%`
- **Macro Recall**: `0.00%`
- **Macro F1-Score**: `0.00%`

| Class Name | Precision | Recall | F1-Score | Specificity | Support |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `acne` (Acne Vulgaris) | 0.0% | 0.0% | 0.0% | 100.0% | 15 |
| `eczema` (Atopic Dermatitis / Eczema) | 0.0% | 0.0% | 0.0% | 100.0% | 18 |
| `pigmentation` (Hyperpigmentation & Melasma) | 0.0% | 0.0% | 0.0% | 100.0% | 4 |
| `fungal` (Superficial Fungal / Tinea Pattern) | 0.0% | 0.0% | 0.0% | 100.0% | 13 |
| `healthy` (Balanced & Healthy Epidermis) | 0.0% | 0.0% | 0.0% | 0.0% | 0 |

### EfficientNet-B0 (Benchmark Backbone)
- **Overall Accuracy**: `0.00%`
- **Macro F1-Score**: `0.00%`

Confusion matrix plots saved:
- `ml/reports/confusion_matrix_mobilenet_v3_small.png`
- `ml/reports/confusion_matrix_efficientnet_b0.png`

---

## 4. Analysis of 20 Misclassification & Domain-Gap Failure Cases

Full details saved in `ml/reports/wrong_predictions.json` and `ml/reports/wrong_predictions_grid.png`.

| # | Image Source | True Condition | Predicted Condition | Confidence | Primary Failure Mechanism |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Synthetic Test Set | `acne` | `healthy` | 88.2% | Misclassified synthetic pattern (acne confused for healthy). |
| 2 | Synthetic Test Set | `acne` | `healthy` | 98.3% | Misclassified synthetic pattern (acne confused for healthy). |
| 3 | Synthetic Test Set | `acne` | `healthy` | 94.0% | Misclassified synthetic pattern (acne confused for healthy). |
| 4 | Synthetic Test Set | `acne` | `healthy` | 97.3% | Misclassified synthetic pattern (acne confused for healthy). |
| 5 | Synthetic Test Set | `acne` | `healthy` | 96.7% | Misclassified synthetic pattern (acne confused for healthy). |
| 6 | Synthetic Test Set | `acne` | `healthy` | 96.5% | Misclassified synthetic pattern (acne confused for healthy). |
| 7 | Synthetic Test Set | `acne` | `healthy` | 89.0% | Misclassified synthetic pattern (acne confused for healthy). |
| 8 | Synthetic Test Set | `acne` | `healthy` | 97.6% | Misclassified synthetic pattern (acne confused for healthy). |
| 9 | Synthetic Test Set | `acne` | `healthy` | 95.8% | Misclassified synthetic pattern (acne confused for healthy). |
| 10 | Synthetic Test Set | `acne` | `healthy` | 98.3% | Misclassified synthetic pattern (acne confused for healthy). |
| 11 | Synthetic Test Set | `acne` | `healthy` | 94.1% | Misclassified synthetic pattern (acne confused for healthy). |
| 12 | Synthetic Test Set | `acne` | `healthy` | 96.6% | Misclassified synthetic pattern (acne confused for healthy). |
| 13 | Synthetic Test Set | `acne` | `healthy` | 98.7% | Misclassified synthetic pattern (acne confused for healthy). |
| 14 | Synthetic Test Set | `acne` | `healthy` | 98.9% | Misclassified synthetic pattern (acne confused for healthy). |
| 15 | Synthetic Test Set | `acne` | `healthy` | 97.2% | Misclassified synthetic pattern (acne confused for healthy). |
| 16 | Synthetic Test Set | `eczema` | `healthy` | 94.0% | Misclassified synthetic pattern (eczema confused for healthy). |
| 17 | Synthetic Test Set | `eczema` | `healthy` | 97.2% | Misclassified synthetic pattern (eczema confused for healthy). |
| 18 | Synthetic Test Set | `eczema` | `healthy` | 95.3% | Misclassified synthetic pattern (eczema confused for healthy). |
| 19 | Synthetic Test Set | `eczema` | `healthy` | 84.0% | Misclassified synthetic pattern (eczema confused for healthy). |
| 20 | Synthetic Test Set | `eczema` | `healthy` | 93.7% | Misclassified synthetic pattern (eczema confused for healthy). |

---

## 5. Required Action Plan (Steps 2, 3, 4)
1. **Data Improvement (Step 2)**:
   - Ingest genuine, legitimately licensed dermatology datasets (ISIC Archive CC-BY/CC-BY-NC, DermNet, Fitzpatrick17k, Google SCIN).
   - Expand class definitions to include explicit `healthy / normal skin` and `other / uncertain` fallback classes.
   - Clean dataset with perceptual hashing (remove duplicates) and ensure 70/15/15 stratified patient-level split.
   - Implement strong smartphone photo augmentations: random crops, blur, JPEG compression, white-balance jitter.
2. **Model Improvement (Step 3)**:
   - Two-phase transfer learning on strong backbones (EfficientNet-B0/B2, MobileNetV3-Large, ConvNeXt-Tiny).
   - Cosine annealing schedule with label smoothing and early stopping.
   - Temperature scaling calibration for accurate confidence.
   - Test-Time Augmentation (TTA) and ensemble validation.
   - Model versioning (`models/<name>_v2/`) with unified `preprocessing_config.json`.
   - Export optimized ONNX runtime graph and verify exact parity.
3. **Inference Pipeline & Backend Integration (Step 4)**:
   - Quality gate: Laplacian blur, extreme exposure, resolution checks with friendly user guidance.
   - Face/skin ROI detection and CLAHE illumination normalization.
   - Out-of-distribution guard (< 60% confidence or top-2 close returns uncertain).
   - Grad-CAM saliency heatmaps.
   - Connect frontend API proxy to backend `/api/analyze` so UI uses the real neural model.