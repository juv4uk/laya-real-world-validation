# Baseline vs fine-tuned comparison

- Baseline source: `built-in multilingual`
- Fine-tuned source: `C:\Users\juv4u\AI\Laya\artifacts\laya-multilingual-uk-tech-v1`
- Independent test rows: 36 (one `state` yields one `domain` and one `failure` item)

## Task `domain`

| metric | baseline | fine-tuned | delta |
|---|---:|---:|---:|
| accuracy | 0.611 | 0.694 | +0.083 |
| macro F1 | 0.609 | 0.637 | +0.029 |
| macro precision | 0.692 | 0.653 | -0.039 |
| macro recall | 0.593 | 0.639 | +0.046 |
| ECE | 0.176 | 0.166 | -0.010 |
| Brier top-1 | 0.206 | 0.193 | -0.013 |
| mean confidence | 0.618 | 0.655 | +0.037 |

Paired bootstrap over 36 rows, 5000 resamples: delta accuracy +0.083, 95% CI [-0.028, +0.194], share > 0 = 0.883.

### Per-language accuracy

| lang | n | baseline acc | fine-tuned acc | delta | baseline macroF1 | fine-tuned macroF1 |
|---|---:|---:|---:|---:|---:|---:|
| en | 12 | 0.667 | 0.750 | +0.083 | 0.628 | 0.656 |
| uk | 12 | 0.500 | 0.583 | +0.083 | 0.514 | 0.540 |
| uk-en | 12 | 0.667 | 0.750 | +0.083 | 0.600 | 0.650 |

### Per-class F1

| label | support | baseline F1 | fine-tuned F1 | delta |
|---|---:|---:|---:|---:|
| build_toolchain | 6 | 0.400 | 0.667 | +0.267 |
| application_logic | 9 | 0.714 | 0.667 | -0.048 |
| user_interface | 6 | 0.800 | 0.800 | +0.000 |
| network | 6 | 0.857 | 0.857 | +0.000 |
| operating_system | 6 | 0.727 | 0.833 | +0.106 |
| unknown_or_multiple | 3 | 0.154 | 0.000 | -0.154 |

### Confusion matrix — baseline (rows true, cols predicted)

```
                    buil appl user netw oper unkn
build_toolchain        2    0    0    0    0    4
application_logic      1    5    0    0    1    2
user_interface         0    0    4    0    0    2
network                0    0    0    6    0    0
operating_system       0    0    0    1    4    1
unknown_or_multiple    1    0    0    1    0    1
```

### Confusion matrix — fine-tuned (rows true, cols predicted)

```
                    buil appl user netw oper unkn
build_toolchain        4    0    0    0    0    2
application_logic      1    6    0    0    1    1
user_interface         0    2    4    0    0    0
network                0    0    0    6    0    0
operating_system       0    0    0    1    5    0
unknown_or_multiple    1    1    0    1    0    0
```

## Task `failure`

| metric | baseline | fine-tuned | delta |
|---|---:|---:|---:|
| accuracy | 0.611 | 0.778 | +0.167 |
| macro F1 | 0.560 | 0.727 | +0.167 |
| macro precision | 0.714 | 0.735 | +0.021 |
| macro recall | 0.583 | 0.750 | +0.167 |
| ECE | 0.164 | 0.271 | +0.107 |
| Brier top-1 | 0.182 | 0.200 | +0.018 |
| mean confidence | 0.615 | 0.560 | -0.055 |

Paired bootstrap over 36 rows, 5000 resamples: delta accuracy +0.167, 95% CI [+0.028, +0.306], share > 0 = 0.985.

### Per-language accuracy

| lang | n | baseline acc | fine-tuned acc | delta | baseline macroF1 | fine-tuned macroF1 |
|---|---:|---:|---:|---:|---:|---:|
| en | 12 | 0.667 | 0.833 | +0.167 | 0.625 | 0.783 |
| uk | 12 | 0.417 | 0.750 | +0.333 | 0.259 | 0.725 |
| uk-en | 12 | 0.750 | 0.750 | +0.000 | 0.633 | 0.621 |

### Per-class F1

| label | support | baseline F1 | fine-tuned F1 | delta |
|---|---:|---:|---:|---:|
| build_failure | 6 | 0.600 | 0.769 | +0.169 |
| initialization_failure | 3 | 0.800 | 0.857 | +0.057 |
| runtime_failure | 6 | 0.667 | 0.923 | +0.256 |
| event_handling_failure | 3 | 0.500 | 0.800 | +0.300 |
| rendering_failure | 3 | 1.000 | 1.000 | +0.000 |
| connectivity_failure | 6 | 0.632 | 0.667 | +0.035 |
| device_detection_failure | 6 | 0.286 | 0.800 | +0.514 |
| unknown_or_multiple | 3 | 0.000 | 0.000 | +0.000 |

### Confusion matrix — baseline (rows true, cols predicted)

```
                         buil init runt even rend conn devi unkn
build_failure               3    0    3    0    0    0    0    0
initialization_failure      0    2    0    0    0    1    0    0
runtime_failure             0    0    6    0    0    0    0    0
event_handling_failure      0    0    2    1    0    0    0    0
rendering_failure           0    0    0    0    3    0    0    0
connectivity_failure        0    0    0    0    0    6    0    0
device_detection_failure    0    0    1    0    0    4    1    0
unknown_or_multiple         1    0    0    0    0    2    0    0
```

### Confusion matrix — fine-tuned (rows true, cols predicted)

```
                         buil init runt even rend conn devi unkn
build_failure               5    0    1    0    0    0    0    0
initialization_failure      0    3    0    0    0    0    0    0
runtime_failure             0    0    6    0    0    0    0    0
event_handling_failure      0    0    0    2    0    1    0    0
rendering_failure           0    0    0    0    3    0    0    0
connectivity_failure        0    1    0    0    0    5    0    0
device_detection_failure    0    0    0    0    0    2    4    0
unknown_or_multiple         2    0    0    0    0    1    0    0
```

## Legacy regression (`test_laya_*.py` schemas, not the independent test)

| source | n | baseline acc | fine-tuned acc | delta |
|---|---:|---:|---:|---:|
| test_laya_fusion.py | 8 | 0.750 | 0.625 | -0.125 |
| test_laya_hierarchical.py | 16 | 0.438 | 0.375 | -0.062 |
| test_laya_independent.py | 16 | 0.750 | 0.625 | -0.125 |
| test_laya_matrix.py | 8 | 0.500 | 0.500 | +0.000 |
| test_laya_matrix_gpu_verified.py | 8 | 0.500 | 0.500 | +0.000 |
| test_laya_ui_gate.py | 8 | 0.750 | 0.500 | -0.250 |
| **overall** | 64 | 0.609 | 0.516 | -0.094 |

## Latency and VRAM

| metric | baseline | fine-tuned |
|---|---:|---:|
| mean ms | 167.3 | 207.5 |
| median ms | 166.0 | 197.3 |
| p95 ms | 174.7 | 249.6 |
| peak VRAM MiB | 1512 | 1510 |
| current VRAM MiB | 1255 | 1255 |
