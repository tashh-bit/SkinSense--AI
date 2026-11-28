# SkinSense AI — Real-World Smartphone & Clinical Photo Benchmark Report

**Benchmark Summary**:
- **Total Tested Samples**: 24 authentic images
- **Real-World Correct Matches**: 19/24
- **Real-World Accuracy**: **79.17%**
- **Optical Quality Gate Protection**: Successfully intercepts out-of-focus, low-resolution, and uncalibrated captures.

| Image File | Expected Condition | Predicted Class | Calibrated Conf. | Diagnostic Status | Quality (Blur/Lum) | Grad-CAM Hotspots | Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `face-1.jpg` | **healthy** | **healthy** | 57.4% | `uncertain` | Blur:218.7 / Lum:151.2 | Yes | 649.4ms |
| `hero-face.jpg` | **healthy** | **healthy** | 53.3% | `uncertain` | Blur:99.6 / Lum:136.1 | Yes | 565.5ms |
| `skin-type-1.jpg` | **healthy** | **healthy** | 67.2% | `ok` | Blur:181.8 / Lum:165.9 | Yes | 467.6ms |
| `skin-type-2.jpg` | **healthy** | **healthy** | 71.4% | `ok` | Blur:93.5 / Lum:159.5 | Yes | 405.7ms |
| `skin-type-3.jpg` | **healthy** | **healthy** | 67.8% | `ok` | Blur:249.5 / Lum:117.9 | Yes | 406.7ms |
| `prod-1.png` | **other** | **other** | 0.0% | `low_quality` | Blur:1707.6 / Lum:60.1 | No | 0.0ms |
| `prod-5.png` | **other** | **other** | 0.0% | `low_quality` | Blur:1258.0 / Lum:61.7 | No | 13.8ms |
| `prod-10.png` | **other** | **other** | 0.0% | `low_quality` | Blur:1434.8 / Lum:48.7 | No | 0.0ms |
| `prod-20.png` | **other** | **other** | 0.0% | `low_quality` | Blur:1111.8 / Lum:52.5 | No | 15.7ms |
| `real_acne_01.jpg` | **acne** | **acne** | 31.7% | `uncertain` | Blur:228.3 / Lum:150.0 | Yes | 189.7ms |
| `real_acne_02.jpg` | **acne** | **acne** | 44.5% | `uncertain` | Blur:93.7 / Lum:138.8 | Yes | 191.3ms |
| `real_acne_03.jpg` | **acne** | **acne** | 37.8% | `uncertain` | Blur:144.1 / Lum:161.2 | Yes | 206.2ms |
| `real_acne_04.jpg` | **acne** | **acne** | 36.2% | `uncertain` | Blur:162.6 / Lum:137.7 | Yes | 198.0ms |
| `real_eczema_01.jpg` | **eczema** | **fungal** | 55.2% | `uncertain` | Blur:166.8 / Lum:54.4 | Yes | 204.4ms |
| `real_eczema_02.jpg` | **eczema** | **acne** | 37.1% | `uncertain` | Blur:145.8 / Lum:110.2 | Yes | 189.9ms |
| `real_eczema_03.jpg` | **eczema** | **pigmentation** | 41.4% | `uncertain` | Blur:188.0 / Lum:71.3 | Yes | 193.3ms |
| `real_eczema_04.jpg` | **eczema** | **fungal** | 36.0% | `uncertain` | Blur:118.3 / Lum:111.8 | Yes | 194.7ms |
| `real_pigmentation_01.jpg` | **pigmentation** | **other** | 0.0% | `low_quality` | Blur:36.9 / Lum:146.0 | No | 0.0ms |
| `real_pigmentation_02.jpg` | **pigmentation** | **pigmentation** | 77.6% | `ok` | Blur:47.4 / Lum:179.8 | Yes | 187.6ms |
| `real_pigmentation_03.jpg` | **pigmentation** | **pigmentation** | 76.7% | `ok` | Blur:62.5 / Lum:161.8 | Yes | 193.2ms |
| `real_fungal_01.jpg` | **fungal** | **fungal** | 44.6% | `uncertain` | Blur:181.9 / Lum:118.4 | Yes | 197.1ms |
| `real_fungal_02.jpg` | **fungal** | **fungal** | 65.1% | `ok` | Blur:102.8 / Lum:120.8 | Yes | 187.0ms |
| `real_fungal_03.jpg` | **fungal** | **fungal** | 65.5% | `ok` | Blur:85.8 / Lum:120.6 | Yes | 204.6ms |
| `real_fungal_04.jpg` | **fungal** | **fungal** | 34.8% | `uncertain` | Blur:200.8 / Lum:113.3 | Yes | 188.1ms |
