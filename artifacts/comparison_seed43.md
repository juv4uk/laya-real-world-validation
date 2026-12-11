# Baseline vs fine-tuned comparison

- Baseline source: `built-in multilingual`
- Fine-tuned source: `C:\Users\juv4u\AI\Laya\artifacts\laya-multilingual-uk-tech-v1-seed43`
- Independent test rows: 36 (one `state` yields one `domain` and one `failure` item)

## Task `domain`

| metric | baseline | fine-tuned | delta |
|---|---:|---:|---:|
| accuracy | 0.611 | 0.667 | +0.056 |
| macro F1 | 0.609 | 0.635 | +0.026 |
| macro precision | 0.692 | 0.669 | -0.022 |
| macro recall | 0.593 | 0.620 | +0.028 |
| ECE | 0.176 | 0.119 | -0.057 |
| Brier top-1 | 0.206 | 0.180 | -0.025 |
| mean confidence | 0.618 | 0.645 | +0.027 |

Paired bootstrap over 36 rows, 5000 resamples: delta accuracy +0.056, 95% CI [-0.056, +0.167], share > 0 = 0.785.

### Per-language accuracy

| lang | n | baseline acc | fine-tuned acc | delta | baseline macroF1 | fine-tuned macroF1 |
|---|---:|---:|---:|---:|---:|---:|
| en | 12 | 0.667 | 0.750 | +0.083 | 0.628 | 0.683 |
| uk | 12 | 0.500 | 0.500 | +0.000 | 0.514 | 0.511 |
| uk-en | 12 | 0.667 | 0.750 | +0.083 | 0.600 | 0.650 |

### Per-class F1

| label | support | baseline F1 | fine-tuned F1 | delta |
|---|---:|---:|---:|---:|
| build_toolchain | 6 | 0.400 | 0.545 | +0.145 |
| application_logic | 9 | 0.714 | 0.667 | -0.048 |
| user_interface | 6 | 0.800 | 0.909 | +0.109 |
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
build_toolchain        3    0    0    0    0    3
application_logic      1    5    0    0    1    2
user_interface         0    0    5    0    0    1
network                0    0    0    6    0    0
operating_system       0    0    0    1    5    0
unknown_or_multiple    1    1    0    1    0    0
```

## Task `failure`

| metric | baseline | fine-tuned | delta |
|---|---:|---:|---:|
| accuracy | 0.611 | 0.667 | +0.056 |
| macro F1 | 0.560 | 0.626 | +0.065 |
| macro precision | 0.714 | 0.732 | +0.018 |
| macro recall | 0.583 | 0.625 | +0.042 |
| ECE | 0.164 | 0.102 | -0.061 |
| Brier top-1 | 0.182 | 0.180 | -0.002 |
| mean confidence | 0.615 | 0.594 | -0.021 |

Paired bootstrap over 36 rows, 5000 resamples: delta accuracy +0.056, 95% CI [-0.056, +0.167], share > 0 = 0.784.

### Per-language accuracy

| lang | n | baseline acc | fine-tuned acc | delta | baseline macroF1 | fine-tuned macroF1 |
|---|---:|---:|---:|---:|---:|---:|
| en | 12 | 0.667 | 0.750 | +0.083 | 0.625 | 0.675 |
| uk | 12 | 0.417 | 0.500 | +0.083 | 0.259 | 0.383 |
| uk-en | 12 | 0.750 | 0.750 | +0.000 | 0.633 | 0.646 |

### Per-class F1

| label | support | baseline F1 | fine-tuned F1 | delta |
|---|---:|---:|---:|---:|
| build_failure | 6 | 0.600 | 0.545 | -0.054 |
| initialization_failure | 3 | 0.800 | 0.800 | +0.000 |
| runtime_failure | 6 | 0.667 | 0.571 | -0.095 |
| event_handling_failure | 3 | 0.500 | 0.500 | +0.000 |
| rendering_failure | 3 | 1.000 | 1.000 | +0.000 |
| connectivity_failure | 6 | 0.632 | 0.923 | +0.291 |
| device_detection_failure | 6 | 0.286 | 0.667 | +0.381 |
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
build_failure               3    0    3    0    0    0    0    0
initialization_failure      0    2    1    0    0    0    0    0
runtime_failure             0    0    6    0    0    0    0    0
event_handling_failure      0    0    2    1    0    0    0    0
rendering_failure           0    0    0    0    3    0    0    0
connectivity_failure        0    0    0    0    0    6    0    0
device_detection_failure    0    0    2    0    0    1    3    0
unknown_or_multiple         2    0    1    0    0    0    0    0
```

## Legacy regression (`test_laya_*.py` schemas, not the independent test)

| source | n | baseline acc | fine-tuned acc | delta |
|---|---:|---:|---:|---:|
| test_laya_fusion.py | 8 | 0.750 | 0.625 | -0.125 |
| test_laya_hierarchical.py | 16 | 0.438 | 0.438 | +0.000 |
| test_laya_independent.py | 16 | 0.750 | 0.750 | +0.000 |
| test_laya_matrix.py | 8 | 0.500 | 0.500 | +0.000 |
| test_laya_matrix_gpu_verified.py | 8 | 0.500 | 0.500 | +0.000 |
| test_laya_ui_gate.py | 8 | 0.750 | 0.625 | -0.125 |
| **overall** | 64 | 0.609 | 0.578 | -0.031 |

## Latency and VRAM

| metric | baseline | fine-tuned |
|---|---:|---:|
| mean ms | 167.3 | 185.8 |
| median ms | 166.0 | 181.0 |
| p95 ms | 174.7 | 203.4 |
| peak VRAM MiB | 1512 | 1510 |
| current VRAM MiB | 1255 | 1255 |
