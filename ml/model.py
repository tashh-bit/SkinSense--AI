"""
SkinSense AI - Deep Learning Model Architectures & Transfer Learning Models
Evaluates and wraps MobileNetV3, EfficientNet-B0, and ResNet architectures for skin classification.
"""
from typing import Optional
import numpy as np
import torch
import torch.nn as nn
import torchvision.models as models

from ml.config import NUM_CLASSES


class SkinClassifier(nn.Module):
    """
    Modular Transfer-Learning Wrapper for Skin Condition Classification.
    Supports MobileNetV3, EfficientNet-B0, and ResNet backbones with
    custom classification heads and progressive layer unfreezing.
    """
    def __init__(
        self,
        architecture: str = "mobilenet_v3_small",
        num_classes: int = NUM_CLASSES,
        pretrained: bool = True,
        dropout_rate: float = 0.3
    ):
        super().__init__()
        self.architecture = architecture.lower()
        self.num_classes = num_classes

        if "mobilenet" in self.architecture:
            if "large" in self.architecture:
                weights = models.MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
                base_model = models.mobilenet_v3_large(weights=weights)
                in_features = base_model.classifier[0].in_features
            else:
                weights = models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
                base_model = models.mobilenet_v3_small(weights=weights)
                in_features = base_model.classifier[0].in_features

            self.features = base_model.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_features, 256),
                nn.BatchNorm1d(256),
                nn.Hardswish(),
                nn.Dropout(p=dropout_rate),
                nn.Linear(256, num_classes)
            )

        elif "efficientnet" in self.architecture:
            if "b2" in self.architecture:
                weights = models.EfficientNet_B2_Weights.DEFAULT if pretrained else None
                base_model = models.efficientnet_b2(weights=weights)
            elif "b3" in self.architecture:
                weights = models.EfficientNet_B3_Weights.DEFAULT if pretrained else None
                base_model = models.efficientnet_b3(weights=weights)
            else:
                weights = models.EfficientNet_B0_Weights.DEFAULT if pretrained else None
                base_model = models.efficientnet_b0(weights=weights)
            in_features = base_model.classifier[1].in_features

            self.features = base_model.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_features, 256),
                nn.BatchNorm1d(256),
                nn.SiLU(),
                nn.Dropout(p=dropout_rate),
                nn.Linear(256, num_classes)
            )

        elif "convnext" in self.architecture:
            weights = models.ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None
            base_model = models.convnext_tiny(weights=weights)
            in_features = 768
            self.features = base_model.features
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_features, 256),
                nn.BatchNorm1d(256),
                nn.GELU(),
                nn.Dropout(p=dropout_rate),
                nn.Linear(256, num_classes)
            )

        elif "resnet" in self.architecture:
            if "34" in self.architecture:
                weights = models.ResNet34_Weights.DEFAULT if pretrained else None
                base_model = models.resnet34(weights=weights)
            else:
                weights = models.ResNet18_Weights.DEFAULT if pretrained else None
                base_model = models.resnet18(weights=weights)
                
            in_features = base_model.fc.in_features
            # Remove original fc
            base_model.fc = nn.Identity()
            self.features = base_model
            self.pool = nn.Identity()
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Linear(in_features, 256),
                nn.BatchNorm1d(256),
                nn.ReLU(inplace=True),
                nn.Dropout(p=dropout_rate),
                nn.Linear(256, num_classes)
            )
        else:
            raise ValueError(f"Unsupported architecture: {architecture}. Choose mobilenet_v3_small, mobilenet_v3_large, efficientnet_b0, convnext_tiny, or resnet18/34.")

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.features(x)
        x = self.pool(x)
        logits = self.classifier(x)
        return logits

    def freeze_backbone(self):
        """Freezes feature extractor weights for initial classification head alignment."""
        for param in self.features.parameters():
            param.requires_grad = False
        for param in self.classifier.parameters():
            param.requires_grad = True

    def unfreeze_backbone(self, unfreeze_all: bool = True):
        """Unfreezes feature extractor for end-to-end differential fine-tuning."""
        for param in self.features.parameters():
            param.requires_grad = True
        for param in self.classifier.parameters():
            param.requires_grad = True


def get_model(
    architecture: str = "mobilenet_v3_small",
    num_classes: int = NUM_CLASSES,
    pretrained: bool = True
) -> SkinClassifier:
    """Factory helper to build skin classification model."""
    return SkinClassifier(
        architecture=architecture,
        num_classes=num_classes,
        pretrained=pretrained
    )


class ModelWithTemperature(nn.Module):
    """
    Temperature Scaling wrapper for post-hoc confidence calibration.
    Softens logits by scalar T > 0 learned on the validation partition to minimize ECE.
    """
    def __init__(self, model: nn.Module, temperature: float = 1.0):
        super().__init__()
        self.model = model
        self.temperature = nn.Parameter(torch.ones(1) * float(temperature))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        logits = self.model(x)
        return self.temperature_scale(logits)

    def temperature_scale(self, logits: torch.Tensor) -> torch.Tensor:
        temp = self.temperature.unsqueeze(1).expand(logits.size(0), logits.size(1))
        return logits / temp

    def set_temperature(self, val: float):
        self.temperature.data.fill_(float(val))


def compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 10) -> float:
    """
    Computes Expected Calibration Error (ECE) across prediction probability bins.
    """
    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    confidences = np.max(probs, axis=1)
    predictions = np.argmax(probs, axis=1)
    accuracies = (predictions == labels)

    ece = 0.0
    total_samples = len(labels)
    if total_samples == 0:
        return 0.0

    for bin_lower, bin_upper in zip(bin_boundaries[:-1], bin_boundaries[1:]):
        in_bin = (confidences > bin_lower) & (confidences <= bin_upper)
        prop_in_bin = np.sum(in_bin) / total_samples
        if prop_in_bin > 0:
            acc_in_bin = np.mean(accuracies[in_bin])
            conf_in_bin = np.mean(confidences[in_bin])
            ece += np.abs(conf_in_bin - acc_in_bin) * prop_in_bin

    return float(ece)


class SkinEnsembleClassifier(nn.Module):
    """
    Ensemble classifier aggregating predictions across multiple deep backbones
    with support for Test-Time Augmentation (TTA).
    """
    def __init__(self, models_list: list, weights: Optional[list] = None):
        super().__init__()
        self.models_list = nn.ModuleList(models_list)
        self.weights = weights if weights else [1.0 / len(models_list)] * len(models_list)

    def forward(self, x: torch.Tensor, use_tta: bool = False) -> torch.Tensor:
        if use_tta:
            # TTA: original + horizontal flip
            x_flip = torch.flip(x, dims=[-1])
            p1 = self._predict_prob(x)
            p2 = self._predict_prob(x_flip)
            avg_prob = (p1 + p2) / 2.0
        else:
            avg_prob = self._predict_prob(x)
        # Convert averaged probability back to logit space for standard downstream softmax/losses
        return torch.log(avg_prob.clamp(min=1e-7))

    def _predict_prob(self, x: torch.Tensor) -> torch.Tensor:
        all_probs = []
        for m, w in zip(self.models_list, self.weights):
            logits = m(x)
            probs = torch.softmax(logits, dim=1)
            all_probs.append(probs * w)
        return torch.stack(all_probs).sum(dim=0)

