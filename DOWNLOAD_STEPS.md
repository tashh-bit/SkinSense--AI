# SkinSense AI — Dataset Acquisition & Download Guide (`DOWNLOAD_STEPS.md`)

This guide provides exact, reproducible instructions for acquiring, authenticating, and downloading all clinical and benchmark dermatology datasets utilized in SkinSense AI.

---

## 1. Google SCIN (Skin Condition Image Network)
- **Source**: [google-research-datasets/scin](https://github.com/google-research-datasets/scin)
- **Host**: Google Cloud Storage (`gs://dx-scin-public-data`)
- **License**: SCIN Data Use Public License (Open Research & Clinical Benchmark Permissible)
- **Direct HTTP URL**: `https://storage.googleapis.com/dx-scin-public-data/`
- **Metadata Files**:
  - Cases: `https://storage.googleapis.com/dx-scin-public-data/dataset/scin_cases.csv`
  - Labels: `https://storage.googleapis.com/dx-scin-public-data/dataset/scin_labels.csv`
- **Download Instructions**:
  ```bash
  # Option A: Google Cloud SDK (gcloud CLI)
  gcloud storage cp -r gs://dx-scin-public-data/dataset/ data/raw/scin/

  # Option B: Python script using requests / urllib
  python ml/download_scin.py --target-dir data/raw/scin/
  ```

---

## 2. Fitzpatrick17k Clinical Dermatology Benchmark
- **Source**: Groh et al., CVPR 2021 (`https://github.com/mattgroh/fitzpatrick17k`)
- **License**: Open Academic Research & Clinical Benchmark Permissible
- **Metadata**: `https://raw.githubusercontent.com/mattgroh/fitzpatrick17k/master/fitzpatrick17k.csv`
- **Download Instructions**:
  ```bash
  # 1. Download metadata CSV
  curl -o data/raw/fitzpatrick17k/fitzpatrick17k.csv https://raw.githubusercontent.com/mattgroh/fitzpatrick17k/master/fitzpatrick17k.csv

  # 2. Extract image archives from academic mirror or Zenodo archive
  # https://zenodo.org/record/4662927
  unzip fitzpatrick17k.zip -d data/raw/fitzpatrick17k/images/
  ```

---

## 3. Stanford DDI (Diverse Dermatology Images)
- **Source**: Daneshjou et al., Science Advances 2022 (`https://ddi-dataset.github.io/`)
- **Portal**: [Stanford AIMI Dataset Portal](https://stanfordaimi.azurewebsites.net/datasets/35866158-8196-48d8-87bf-50dca81df965)
- **License**: Stanford AIMI Research Data Use Agreement (Open Academic / Research)
- **Download Instructions**:
  1. Navigate to the Stanford AIMI Portal and register for an academic account.
  2. Accept the Research Data Use Agreement for Diverse Dermatology Images (DDI).
  3. Download `ddi_metadata.csv` and `ddi_images.zip`.
  4. Extract `ddi_images.zip` into `data/raw/stanford_ddi/images/`.
  5. Move `ddi_metadata.csv` to `data/raw/stanford_ddi/ddi_metadata.csv`.

---

## 4. PAD-UFES-20 (Smartphone Dermatology Dataset)
- **Source**: Pacheco et al., Computer Methods and Programs in Biomedicine 2020
- **Portal**: [Mendeley Data — PAD-UFES-20](https://data.mendeley.com/datasets/7vh7p459jh/3)
- **License**: Creative Commons Attribution 4.0 International (CC-BY 4.0)
- **Download Instructions**:
  ```bash
  # Download from Mendeley Data
  curl -L -o pad_ufes_20.zip "https://data.mendeley.com/public-files/datasets/7vh7p459jh/files/e9fd1998-ef43-4dc9-98e9-d75470d06173/file_downloaded"
  unzip pad_ufes_20.zip -d data/raw/pad_ufes_20/
  ```

---

## 5. FFHQ (Flickr-Faces-HQ) & UTKFace (Healthy Skin Controls)
- **Source**: NVIDIA FFHQ Dataset (`https://github.com/NVlabs/ffhq-dataset`) / UTKFace
- **License**: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (CC BY-NC-SA 4.0)
- **Role**: Healthy epidermal controls across diverse age groups and Fitzpatrick phototypes I through VI.
- **Download Instructions**:
  ```bash
  # Download thumbnails (128x128 or 256x256)
  python -c "import urllib.request; urllib.request.urlretrieve('https://raw.githubusercontent.com/NVlabs/ffhq-dataset/master/download_ffhq.py', 'download_ffhq.py')"
  python download_ffhq.py --images data/raw/ffhq_healthy/ --size 256 --num 1000
  ```

---

## 6. ISIC Archive (International Skin Imaging Collaboration)
- **Source**: [isic-archive.com](https://www.isic-archive.com/)
- **License**: CC-BY 4.0 / CC0
- **Role**: Dedicated lesion/cancer head ("Suspicious Mole / Consult Doctor" screening). Kept separate from common inflammatory condition classes.
- **Download Instructions**:
  ```bash
  # Fetch via ISIC API v2
  python ml/download_isic.py --target-dir data/raw/isic_archive/ --limit 1000
  ```
