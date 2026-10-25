# SkinSense AI — Model Backbone Comparison (Step 3)

| Backbone Architecture | Val Accuracy | Val Macro-F1 | Pre-Calibration ECE | Post-Calibration ECE | Optimal Temperature (T) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `mobilenet_v3_small` | 45.07% | 42.62% | 31.23% | 14.77% | 1.869 |
| `efficientnet_b0` | 60.56% | 60.89% | 22.77% | 8.79% | 1.739 |
| `convnext_tiny` | 52.11% | 50.92% | 30.97% | 17.43% | 1.789 |

> **Champion Model**: `efficientnet_b0` selected for production deployment.