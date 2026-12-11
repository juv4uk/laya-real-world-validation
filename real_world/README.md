# real_world/

Real-incident annotation and validation artifacts. Read
[`ANNOTATION_GUIDE.md`](ANNOTATION_GUIDE.md) first, and the full protocol in
[`../REAL_WORLD_VALIDATION_PLAN.md`](../REAL_WORLD_VALIDATION_PLAN.md).

## Local real-world files (generated only when adjudicated data exists)

| file | contents |
|---|---|
| `train.jsonl` | adjudicated `real_incident` rows, training/reference split |
| `validation.jsonl` | adjudicated `real_incident` rows, validation split |
| `calibration.jsonl` | adjudicated `real_incident` rows, calibration split (temperature + abstention fit only) |
| `locked_test.jsonl` | adjudicated `real_incident` rows, sealed test split |
| `legacy_locked.jsonl` | immutable legacy-schema regression slice, **not** incident data |
| `split_manifest.json` | created by `rw_split.py`; hashes, family assignment, seed, protocol version |

The four incident split paths are not tracked in Git and are ignored locally. They are
created by `tools/rw_split.py --require-real` only from adjudicated real incidents.
Never copy `fixtures/` rows into them or commit real incident data.

## Fixtures

`fixtures/` contains artificial incidents and artificial predictions used to test the
tooling end to end. They are not real incidents and never appear in a real split. Run:

```powershell
..\.venv-cu126\Scripts\python.exe tools\rw_selftest.py
```

## Tools

| script | purpose |
|---|---|
| `tools/rw_validate.py` | schema, redaction, duplicate, and manifest checks |
| `tools/rw_leakage.py` | standalone family/incident/state split-leakage check |
| `tools/rw_split.py` | family/time split, writes the locked manifest |
| `tools/rw_manifest.py` | create or verify the manifest and file hashes |
| `tools/rw_agreement.py` | Cohen's kappa, Krippendorff's alpha, label-set Jaccard, adjudication audit |
| `tools/rw_calibration.py` | per-task post-hoc temperature fit/apply, ECE/Brier/NLL/curves/CIs |
| `tools/rw_abstain.py` | fit/apply the decision gate on calibration only |
| `tools/rw_cost.py` | cost-sensitive metrics from `../validation/cost_matrix.yaml` |
| `tools/rw_compare.py` | paired family bootstrap, English subset, cost delta |
| `tools/rw_gates.py` | evaluate frozen gates from `../validation/preregistered_gates.yaml` |
| `tools/rw_selftest.py` | fixture-only end-to-end wiring test |

Serving and benchmarking live in [`serving/`](serving/).
