# SkinSense AI — Multi-Dataset Provenance & Licensing Register (v3)

This document formally records the provenance, licensing terms, image counts, original labels, academic use eligibility, and diagnostic roles of all clinical dermatology datasets incorporated into the SkinSense AI v3 training and evaluation system.

---

## 1. Candidate Datasets Registry

| Dataset Name | Source URL | Image Count | License & Terms | Allowed for Academic Use | Role in Pipeline |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Google SCIN** *(Skin Condition Image Network)* | `https://github.com/google-research-datasets/scin` | ~10,000 images (5,000+ cases) | SCIN Data Use Public License | **YES** (Permissible for research & education) | Primary real-world smartphone source; external test set & domain adaptation |
| **Fitzpatrick17k** | `https://github.com/mattgroh/fitzpatrick17k` | 16,577 images | CC-BY-NC 4.0 / Academic Research Permissible | **YES** (Academic research benchmark) | Cross-sectional clinical photography across Fitzpatrick skin phototypes I–VI |
| **Stanford DDI** *(Diverse Dermatology Images)* | `https://ddi-dataset.github.io/` | 656 images (785 lesions) | Stanford AIMI Research Data Use Agreement | **YES** (Requires academic portal agreement) | High-diversity held-out external benchmark across Fitzpatrick groups |
| **PAD-UFES-20** | `https://data.mendeley.com/datasets/7vh7p459jh/3` | 2,298 smartphone images | CC-BY 4.0 International | **YES** (Open academic use) | Clinical smartphone captures for lesions, eczema, and keratoses |
| **FFHQ & UTKFace** *(Healthy Controls)* | `https://github.com/NVlabs/ffhq-dataset` | 70,000 images (subsampled) | CC BY-NC-SA 4.0 (FFHQ) / Open Academic (UTK) | **YES** (Educational and academic research) | Authentic healthy epidermal controls across age, sex, and Fitzpatrick tones |
| **ISIC Archive & HAM10000** | `https://api.isic-archive.com` / `https://dataverse.harvard.edu` | 25,000+ dermoscopic images | CC-BY 4.0 / CC0 1.0 Universal | **YES** (Open public domain) | Dedicated separate "Suspicious Mole / Consult Doctor" screening head (kept separate from common conditions) |
| **DermNet New Zealand** *(Atlas)* | `https://dermnetnz.org` | ~20,000 clinical macro photos | CC-BY-NC-ND 3.0 / 4.0 | **YES** (Non-commercial educational reference) | High-definition morphological reference for papules, pustules, and fungal annular plaques |

---

## 2. Original Labels & Diagnostic Scope

### A. Google SCIN Original Labels
- **Source Labels**: `eczema`, `allergic contact dermatitis`, `irritant contact dermatitis`, `psoriasis`, `acne`, `folliculitis`, `tinea`, `tinea versicolor`, `urticaria`, `seborrheic dermatitis`, `herpes zoster`, `herpes simplex`, `insect bite`, `o/e - ecchymoses present`, `rosacea`, etc.
- **Mapping**: Mapped directly to unified classes in `label_map.yaml`. Ambiguous multi-label combinations or non-matching conditions (e.g., insect bites, ecchymosis) are excluded.

### B. Fitzpatrick17k Original Labels
- **Source Labels**: 114 distinct fine-grained clinical disease categories including:
  - `acne vulgaris`, `acne`
  - `dyshidrotic eczema`, `eczema`
  - `psoriasis`, `pustular psoriasis`
  - `rosacea`
  - `tinea corporis`, `tinea pedis`, `tinea cruris`, `candidiasis`, `tinea versicolor`
  - `drug induced pigmentary changes`, `urticaria pigmentosa`, `melasma`
- **Mapping**: Unified according to dermatological etiology in `label_map.yaml`.

### C. Stanford DDI Original Labels
- **Source Labels**: Benign vs malignant classifications, plus fine-grained clinical diagnoses (`seborrheic keratosis`, `melanocytic nevus`, `acne`, `eczema`, `tinea`, `psoriasis`).
- **Role**: Preserved as a pure held-out external benchmark to measure true cross-institution generalization.

### D. Healthy Face Datasets (FFHQ / UTKFace)
- **Source Labels**: Intact facial skin crops, devoid of clinical erythema, scaling plaques, comedones, or dysregulated pigmentation.
- **Role**: Healthy class baseline across all 6 Fitzpatrick phototypes.

---

## 3. Strict Dataset Separation & Lesion Head Isolation

As mandated by clinical protocol:
1. **Common Conditions**: `acne`, `eczema`, `pigmentation`, `fungal`, `psoriasis`, `rosacea`, and `healthy` form the primary multi-class classifier.
2. **Neoplastic / Oncological Lesions**: HAM10000 and ISIC melanoma / carcinoma assets are **NEVER** mixed into common condition classes. They are quarantined in `data/raw/isic_archive/` and handled via an isolated suspicious mole warning triage.

---

## 4. Academic Compliance & Privacy Guarantee

- **De-Identification**: All data is completely de-identified with no patient names, dates, or contact information.
- **Zero Web Scraping**: All images are sourced strictly from accredited institutional datasets, open academic research repositories, or public health archives.
