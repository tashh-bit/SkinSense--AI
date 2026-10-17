"""
SkinSense AI - Deep Learning Model Architectures & Transfer Learning Models
Evaluates and wraps MobileNetV3, EfficientNet-B0, and ResNet architectures for skin classification.
"""
from typing import Optional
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
            raise ValueError(f"Unsupported architecture: {architecture}. Choose mobilenet_v3_small, efficientnet_b0, or resnet18/34.")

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
