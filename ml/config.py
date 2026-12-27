"""
SkinSense AI - Machine Learning Configuration & Hyperparameters
"""
from pathlib import Path

try:
    import torch
    _HAS_TORCH = True
except ImportError:
    torch = None  # type: ignore
    _HAS_TORCH = False

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
TRAIN_DIR = PROCESSED_DATA_DIR / "train"
VAL_DIR = PROCESSED_DATA_DIR / "validation"
TEST_DIR = PROCESSED_DATA_DIR / "test"
METADATA_DIR = DATA_DIR / "metadata"

MODELS_DIR = BASE_DIR / "models"
CHECKPOINTS_DIR = MODELS_DIR / "checkpoints"
EXPERIMENTS_DIR = MODELS_DIR / "experiments"

# Ensure directories exist
for p in [RAW_DATA_DIR, TRAIN_DIR, VAL_DIR, TEST_DIR, METADATA_DIR, CHECKPOINTS_DIR, EXPERIMENTS_DIR]:
    p.mkdir(parents=True, exist_ok=True)

# Target Diagnostic Classes (8 Unified Master Classes: 6 conditions + Healthy + Other fallback)
CLASSES = ["acne", "eczema", "pigmentation", "fungal", "psoriasis", "rosacea", "healthy", "other"]
CLASS_TO_IDX = {cls_name: idx for idx, cls_name in enumerate(CLASSES)}
IDX_TO_CLASS = {idx: cls_name for idx, cls_name in enumerate(CLASSES)}
NUM_CLASSES = len(CLASSES)

# Class Metadata & Clinical Names
CLASS_DISPLAY_NAMES = {
    "acne": "Acne (Pimples & Clogged Pores)",
    "eczema": "Eczema (Dry & Irritated Skin)",
    "pigmentation": "Hyperpigmentation (Dark Spots & Uneven Tone)",
    "fungal": "Fungal Skin Infection (Ringworm / Yeast)",
    "psoriasis": "Psoriasis (Thick & Scaly Patches)",
    "rosacea": "Rosacea (Facial Redness & Flushing)",
    "healthy": "Healthy & Balanced Skin",
    "other": "Unspecified Dermal Pattern"
}

# Model Versioning & Preprocessing Serialization
MODELS_V2_DIR = MODELS_DIR / "skinsense_v2"
MODELS_V2_DIR.mkdir(parents=True, exist_ok=True)
MODELS_V3_DIR = MODELS_DIR / "skinsense_v3"
MODELS_V3_DIR.mkdir(parents=True, exist_ok=True)
PREPROCESSING_CONFIG_PATH = MODELS_V3_DIR / "preprocessing_config.json"

# Image Preprocessing & Standardization
IMAGE_SIZE = (224, 224)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

# Reproducibility
RANDOM_SEED = 42

# Training Hyperparameters
BATCH_SIZE = 16
NUM_WORKERS = 0  # 0 for Windows multiprocessing safety
LEARNING_RATE_HEAD = 1e-3
LEARNING_RATE_BACKBONE = 1e-4
WEIGHT_DECAY = 1e-2
EPOCHS = 15
PATIENCE = 5
LABEL_SMOOTHING = 0.05

# Device Selection
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu") if _HAS_TORCH else "cpu"

# Safety & Uncertainty Thresholds (Calibrated for 8-class decision surface)
CONFIDENCE_THRESHOLD = 0.38  # Minimum top-class probability before flagging as uncertain (>3x random baseline 12.5%)
CONFIDENCE_MARGIN_THRESHOLD = 0.10  # Minimum margin between rank-1 and rank-2
MIN_IMAGE_DIMENSION = 100
MAX_IMAGE_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
