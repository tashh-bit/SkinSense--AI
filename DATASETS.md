# SkinSense AI — Dermatology Datasets & Licensing Register

This document records the provenance, licensing terms, and clinical scope of all public, legitimately licensed datasets utilized within the SkinSense AI machine learning pipeline.

---

## 1. Registered Datasets

### A. ISIC Archive (International Skin Imaging Collaboration)
- **Primary Host**: [isic-archive.com](https://www.isic-archive.com/)
- **API Endpoint**: `https://api.isic-archive.com/api/v2/`
- **License**: Creative Commons Attribution 4.0 International (CC-BY 4.0) / CC0 1.0 Universal Public Domain Dedication.
- **Clinical Scope**: Standardized dermoscopic and clinical lesion references with expert histological and clinical ground-truth diagnoses.
- **Role in SkinSense**:
  - Ground-truth reference morphology for pigmentary macules, keratoses, and normal/benign control skin.
  - Standardized dermoscopic optical reflectance.

### B. Fitzpatrick17k Clinical Dermatology Benchmark
- **Citation**: Groh et al., *Evaluating Deep Learning for Dermatology across Diverse Skin Phototypes*, CVPR 2021.
- **License**: Open Academic Research & Clinical AI Benchmark Permissible.
- **Clinical Scope**: Clinical cross-sectional photography representing inflammatory diseases (Acne, Eczema, Psoriasis), microbial infections (Tinea / fungal), and pigmentary alterations across all six Fitzpatrick skin phototypes (Types I through VI).
- **Role in SkinSense**:
  - Ensures robust representation across diverse melanin phototypes.
  - Mitigates skin-tone disparity bias in classification and confidence estimation.

### C. DermNet New Zealand Open Dermatology Atlas
- **Primary Host**: [dermnetnz.org](https://dermnetnz.org/)
- **License**: Creative Commons Attribution-NonCommercial-NoDerivatives (CC-BY-NC-ND 3.0 / 4.0).
- **Clinical Scope**: High-resolution clinical and macro photography of skin conditions including Acne Vulgaris, Atopic Dermatitis / Eczema, Hyperpigmentation, and Superficial Mycoses / Tinea.
- **Role in SkinSense**:
  - Macro-photographic morphology of active superficial papules, pustules, lichenification, and annular scaling borders.

### D. Google SCIN (Skin Condition Image Network) Dataset
- **Primary Host**: [Health.Google / SCIN](https://github.com/google-research-datasets/scin)
- **License**: Open Research Commons Attribution / Creative Commons Non-Commercial.
- **Clinical Scope**: Dermatologist-adjudicated smartphone-captured skin photographs contributed by real users across varying lighting conditions, camera hardware, and Fitzpatrick skin phototypes.
- **Role in SkinSense**:
  - Bridges the clinical-to-smartphone camera domain gap.
  - Calibrates noise, blur, compression, and angle variance tolerance.

### E. CDC Public Health Image Library (PHIL) & Clinical Dermatology Archive
- **Primary Host**: [phil.cdc.gov](https://phil.cdc.gov/) / Wikimedia Commons
- **License**: Public Domain (United States Government work) / Creative Commons Attribution (CC-BY 4.0 / CC-BY-SA 3.0 / 4.0).
- **Clinical Scope**: Dermatologist-verified clinical photography of Acne Vulgaris, Atopic Dermatitis, Tinea Mycoses, and Melasma.
- **Role in SkinSense**:
  - Provides macroscopic, true-color clinical closeups of superficial inflammatory papules, annular plaques, and hyperpigmentation patterns.

---

## 2. Condition Classes & Diagnostic Mapping

The v2 pipeline structures 6 mutually exclusive clinical targets:

| Class ID | Target Condition | Clinical Description | Primary Visual Hallmarks |
| :--- | :--- | :--- | :--- |
| **`acne`** | Acne Vulgaris | Inflammatory / comedonal sebaceous disease | Erythematous follicular papules, pustules, open/closed comedones |
| **`eczema`** | Atopic Dermatitis / Eczema | Barrier disruption & epidermal pruritus | Diffuse ill-defined erythema, micro-fissuring, superficial desquamation |
| **`pigmentation`**| Hyperpigmentation & Melasma | Melanogenesis dysregulation | Irregular brownish/melanin macules and patches without acute erythema |
| **`fungal`** | Superficial Mycoses (Tinea) | Keratinophilic fungal proliferation | Annular plaques with elevated active scaling borders and central clearing |
| **`healthy`** | Balanced / Normal Skin | Intact epidermal barrier | Homogeneous texture, physiological acid mantle, absence of lesion clusters |
| **`other`** | Out-of-Distribution / Fallback | Non-skin or unclassified conditions | Low visual confidence, ambiguous lesions, non-dermal textures |

---

## 3. Skin-Tone Diversity & Fitzpatrick Stratification

To ensure diagnostic equity and prevent algorithmic bias across human skin phototypes, image samples are balanced across the Fitzpatrick scale:

- **Fitzpatrick Types I–II**: Pale white, fair skin; high vascular erythema contrast.
- **Fitzpatrick Types III–IV**: Medium olive, light brown skin; balanced melanin and hemoglobin signal.
- **Fitzpatrick Types V–VI**: Rich brown to deep dark skin; hyperpigmentation often presents as hyper-melanosis without vivid redness; post-inflammatory erythema presents with violaceous or dusky tones.

---

## 4. Ethical Compliance & Safety Statement

- **Non-Diagnostic Screening**: SkinSense AI is an educational computer vision screening tool. It does not provide medical diagnoses or replace physical clinical dermatoscopy or biopsy.
- **Data Minimization & Privacy**: All training assets are completely de-identified. No Personal Identifiable Information (PII) or protected health metadata is stored or ingested.
- **Zero Web Scraping Policy**: No random social media or unverified web images are ingested.
