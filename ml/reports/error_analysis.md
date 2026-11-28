# SkinSense AI — Model v3 Comprehensive Error Analysis Report

**Deployment Architecture**: `ensemble`  

**Evaluated At**: `2026-10-29 20:06:15`  

**Internal Test Accuracy**: **39.62%** | Macro-F1: **45.10%**  

**External SCIN Benchmark Accuracy**: **47.92%** | Macro-F1: **42.41%**  


## 1. Per-Class Performance Breakdown (Internal Held-Out Test Set)

| Clinical Class | Display Name | Support | Precision | Sensitivity / Recall | Specificity | F1-Score |
|:---|:---|:---:|:---:|:---:|:---:|:---:|
| `acne` | Acne Vulgaris | 38 | 43.2% | 50.0% | 79.3% | **46.3%** |
| `eczema` | Atopic Dermatitis / Eczema | 14 | 28.6% | 57.1% | 86.2% | **38.1%** |
| `pigmentation` | Hyperpigmentation & Melasma | 40 | 50.0% | 7.5% | 97.5% | **13.0%** |
| `fungal` | Superficial Fungal / Tinea Pattern | 14 | 25.0% | 28.6% | 91.7% | **26.7%** |
| `psoriasis` | Psoriasis | 12 | 31.8% | 58.3% | 89.8% | **41.2%** |
| `rosacea` | Rosacea | 26 | 33.3% | 26.9% | 89.5% | **29.8%** |
| `healthy` | Balanced & Healthy Epidermis | 12 | 66.7% | 100.0% | 95.9% | **80.0%** |
| `other` | Out-of-Distribution / Non-Skin / Fallback | 3 | 75.0% | 100.0% | 99.4% | **85.7%** |


## 2. Top-5 Most Confused Condition Pairs

| Rank | True Reference Class | Model Predicted As | Error Occurrences | Clinical Confusion Analysis |
|:---:|:---|:---|:---:|:---|
| 1 | **rosacea** | **acne** | 15 | Overlapping morphologic presentation in mobile camera optics. |
| 2 | **fungal** | **eczema** | 8 | Tinea corporis annular rings frequently mimic nummular eczema patches. |
| 3 | **acne** | **psoriasis** | 7 | Overlapping morphologic presentation in mobile camera optics. |
| 4 | **pigmentation** | **acne** | 7 | Overlapping morphologic presentation in mobile camera optics. |
| 5 | **pigmentation** | **eczema** | 7 | Overlapping morphologic presentation in mobile camera optics. |


## 3. Subgroup Fairness & Demographic Disparity (Fitzpatrick Phototypes)

| Fitzpatrick Phototype Group | Test Sample Count | Accuracy | Macro-F1 | Disparity Delta |
|:---|:---:|:---:|:---:|:---:|
| **Fitzpatrick I-II** | 43 | **37.2%** | 22.9% | +16.08% |
| **Fitzpatrick III-IV** | 71 | **21.1%** | 15.5% | 0.0% |
| **Fitzpatrick V-VI** | 42 | **69.0%** | 62.6% | +47.92% |


## 4. Top 10 Most Confident Mistakes

| Rank | Image ID | True Class | Model Predicted | Confidence | Margin | Phototype | Source Dataset |
|:---:|:---|:---|:---|:---:|:---:|:---:|:---|
| 1 | `fungal_SCIN_-55141980325_02` | **fungal** | **eczema** | 87.37% | +85.8% | Fitzpatrick III-IV | Google SCIN (Training Pool) |
| 2 | `rosacea_SCIN_-48927740473_00` | **rosacea** | **acne** | 84.74% | +77.05% | Fitzpatrick III-IV | Google SCIN (Training Pool) |
| 3 | `fungal_SCIN_-55141980325_03` | **fungal** | **eczema** | 79.32% | +77.35% | Fitzpatrick III-IV | Google SCIN (Training Pool) |
| 4 | `rosacea_SCIN_-68111893845_02` | **rosacea** | **acne** | 76.64% | +69.08% | Fitzpatrick I-II | Google SCIN (Training Pool) |
| 5 | `fungal_SCIN_-55141980325_05` | **fungal** | **eczema** | 71.27% | +65.31% | Fitzpatrick III-IV | Google SCIN (Training Pool) |
| 6 | `rosacea_SCIN_-68111893845_03` | **rosacea** | **acne** | 70.01% | +53.59% | Fitzpatrick I-II | Google SCIN (Training Pool) |
| 7 | `pigmentation_SCIN_805885028670_01` | **pigmentation** | **rosacea** | 68.15% | +64.09% | Fitzpatrick III-IV | Google SCIN (Training Pool) |
| 8 | `pigmentation_CLIN_src_pigmen_05` | **pigmentation** | **psoriasis** | 67.63% | +60.52% | Fitzpatrick III-IV | Clinical Dermatology Archive |
| 9 | `pigmentation_CLIN_src_pigmen_04` | **pigmentation** | **psoriasis** | 65.28% | +62.64% | Fitzpatrick I-II | Clinical Dermatology Archive |
| 10 | `pigmentation_CLIN_src_pigmen_03` | **pigmentation** | **psoriasis** | 63.99% | +60.73% | Fitzpatrick III-IV | Clinical Dermatology Archive |


## 5. Visual Artifacts Links

- Visual Confusion Matrix Heatmap: `ml/reports/confusion_matrix_v3.png`

- Contact Sheet of Top Confident Mistakes: `ml/reports/most_confident_mistakes_grid.png`

- Out-of-Fold Confident Learning Suspect Labels: `ml/reports/suspect_noisy_labels_contact_sheet.png`
