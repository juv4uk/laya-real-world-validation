# Laya 0.6.0 — training artifact + real-world validation scaffold

**Author:** [AHAPXICT](https://github.com/juv4uk)

This repository contains two distinct things:

1. A **completed, scoped research fine-tune** of Laya `multilingual` for Ukrainian/English
   technical incidents: `artifacts/laya-multilingual-uk-tech-v1` (seed 42) with a seed-43
   control. See [`TRAINING_REPORT.md`](TRAINING_REPORT.md).
2. A **real-world validation scaffold** that collects, annotates, splits, calibrates and
   evaluates real incidents *without training or changing any weights*. See
   [`REAL_WORLD_VALIDATION_PLAN.md`](REAL_WORLD_VALIDATION_PLAN.md).

The stock `multilingual` checkpoint remains the general default and is untouched. The
fine-tune is registered only under a distinct profile name.

> **Current status:** there are **no real incidents yet**. The real split files are not tracked in Git; `rw_split.py` creates `real_world/train.jsonl`, `validation.jsonl`, `calibration.jsonl` and `locked_test.jsonl` locally after adjudicated incidents exist. Git ignores those paths to avoid publishing private logs. Every fixture result below is an *infrastructure* result, not model quality.

## Environment

Only use the project virtual environment; do not modify global Python/CUDA or
`site-packages`.

```powershell
.\.venv-cu126\Scripts\python.exe --version
.\.venv-cu126\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

## 1. Run the whole fixture self-test (no GPU, no model)

This generates artificial fixtures, splits them, locks a manifest, runs agreement,
calibration, abstention, cost, comparison and gate evaluation, and asserts the wiring.
It never writes into the real split files.

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_selftest.py
```

Expected: `SELFTEST PASS: all tools wired; results are fixture-only, not model quality.`

## 2. Validate incident JSONL (real intake)

```powershell
# Schema + redaction checks. --real-only rejects synthetic_fixture rows.
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_validate.py `
    --file real_world\intake.jsonl --real-only

# Alongside a manifest: family/state disjointness and file hashes.
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_validate.py `
    --file real_world\train.jsonl `
    --file real_world\validation.jsonl `
    --file real_world\calibration.jsonl `
    --file real_world\locked_test.jsonl `
    --require-adjudicated --real-only --manifest real_world\split_manifest.json
```

Schema: `real_world/schema/incident.schema.json`. Templates:
`real_world/schema/templates/`. Guide: `real_world/ANNOTATION_GUIDE.md`.

## 3. Create and lock the split

```powershell
# Real data only. Refuses to overwrite an existing locked manifest without --force.
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_split.py `
    --source real_world\intake.jsonl --out-dir real_world --require-real

.\.venv-cu126\Scripts\python.exe real_world\tools\rw_manifest.py `
    --verify --out-dir real_world
```

The manifest stores protocol version, split seed, per-file SHA-256, family→split
assignment, incident timestamps and state hashes. `legacy_locked.jsonl` is a separate
immutable snapshot (`legacy_locked.sha256`, `legacy_locked.meta.json`) and never enters
the incident splits.

Standalone leakage report (useful if splits were assembled by hand):

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_leakage.py --split-dir real_world
```

Fixture variant (writes under `real_world/fixtures/split/`):

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_split.py `
    --source real_world\fixtures\demo_incidents.jsonl `
    --out-dir real_world\fixtures\split --allow-fixtures --allow-unresolved --force
```

## 4. Inter-annotator agreement

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_agreement.py `
    --file real_world\intake.jsonl --json-out real_world\reports\agreement.json
```

Reports pairwise Cohen's kappa, nominal Krippendorff's alpha, label-set Jaccard
agreement, disagreement counts, adjudication match rates, and the ambiguity audit.

## 5. Calibration (fit on calibration only)

The input is one prediction row per incident per profile with `expected`, `pred`,
`probabilities`, `raw_answer_confidence`, optional `logits`, plus `language` and
`signals` (see `real_world/tools/rw_calibration.py`).

```powershell
# Fit per-task temperatures on the calibration split.
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_calibration.py fit `
    --predictions real_world\predictions\multilingual.calibration.jsonl `
    --out real_world\calibration\multilingual.calibration_profile.json

# Apply to calibration itself (for the abstention fit) and to the locked test.
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_calibration.py apply `
    --predictions real_world\predictions\multilingual.calibration.jsonl `
    --profile real_world\calibration\multilingual.calibration_profile.json `
    --out real_world\predictions\multilingual.calibration.calibrated.jsonl `
    --report real_world\reports\multilingual.calibration.calibration.json

.\.venv-cu126\Scripts\python.exe real_world\tools\rw_calibration.py apply `
    --predictions real_world\predictions\multilingual.locked_test.jsonl `
    --profile real_world\calibration\multilingual.calibration_profile.json `
    --out real_world\predictions\multilingual.locked_test.calibrated.jsonl `
    --report real_world\reports\multilingual.locked_test.calibration.json
```

Reports ECE, Brier, NLL, calibration curves, confident errors, and family-level bootstrap
CIs for both metrics and paired calibrated-minus-raw differences. Raw probabilities and
logits stay in the output.

Repeat with `--predictions ...\laya-uk-tech-v1...` for the fine-tune.

## 6. Abstention (fit on calibration, apply to locked test)

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_abstain.py fit `
    --predictions real_world\predictions\multilingual.calibration.calibrated.jsonl `
    --target-error 0.10 --min-coverage 0.40 `
    --out real_world\calibration\multilingual.abstention.json

.\.venv-cu126\Scripts\python.exe real_world\tools\rw_abstain.py apply `
    --predictions real_world\predictions\multilingual.locked_test.calibrated.jsonl `
    --policy real_world\calibration\multilingual.abstention.json `
    --report real_world\reports\multilingual.locked_test.abstention.json
```

Outcomes: `accepted`, `needs_review`, `insufficient_information`, `multiple_causes`,
`conflicting_predictions`. The policy is frozen after fitting; the locked test only
measures coverage, selective accuracy, selective risk, accepted errors and review count.

## 7. Cost-sensitive evaluation

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_cost.py `
    --predictions real_world\predictions\multilingual.locked_test.calibrated.jsonl `
    --policy real_world\calibration\multilingual.abstention.json `
    --costs validation\cost_matrix.yaml `
    --report real_world\reports\multilingual.locked_test.cost.json
```

Reports total cost, cost per incident, confident-error count/rate, unnecessary-review
rate, and missed critical errors separately from accuracy/macro-F1.

## 8. Paired family bootstrap + gates

```powershell
.\.venv-cu126\Scripts\python.exe real_world\tools\rw_compare.py `
    --base real_world\predictions\multilingual.locked_test.calibrated.jsonl `
    --fine real_world\predictions\laya-uk-tech-v1.locked_test.calibrated.jsonl `
    --base-policy real_world\calibration\multilingual.abstention.json `
    --fine-policy real_world\calibration\laya-uk-tech-v1.abstention.json `
    --costs validation\cost_matrix.yaml `
    --report real_world\reports\compare.locked_test.json

.\.venv-cu126\Scripts\python.exe real_world\tools\rw_gates.py `
    --gates validation\preregistered_gates.yaml `
    --compare real_world\reports\compare.locked_test.json `
    --base-cost real_world\reports\multilingual.locked_test.cost.json `
    --fine-cost real_world\reports\laya-uk-tech-v1.locked_test.cost.json `
    --base-abstention real_world\reports\multilingual.locked_test.abstention.json `
    --fine-abstention real_world\reports\laya-uk-tech-v1.locked_test.abstention.json `
    --legacy real_world\reports\legacy.locked_test.json `
    --manifest real_world\split_manifest.json `
    --report real_world\reports\gates.locked_test.json
```

Gates return `pass`, `fail`, or `not_evaluated`. Fill the manifest hash in
`validation/preregistered_gates.yaml` at lock time; changing any threshold is a new
protocol version.

## 9. Serve profiles and benchmark (GPU, real checkpoints)

```powershell
# Health check: registration only; nothing is loaded yet.
.\.venv-cu126\Scripts\python.exe real_world\serving\serve_profiles.py --health-only

# Local JSON service on 127.0.0.1; max_loaded=1, distinct profile names.
.\.venv-cu126\Scripts\python.exe real_world\serving\serve_profiles.py `
    --profiles real_world\serving\profiles.yaml --host 127.0.0.1 --port 8765

# Latency / VRAM / swap benchmark. Run on the GPU host, separately from fixture checks.
.\.venv-cu126\Scripts\python.exe real_world\serving\bench_profiles.py `
    --profiles real_world\serving\profiles.yaml --repeats 20 `
    --out real_world\reports\serving_benchmark.json
```

The service registers `multilingual`, `laya-uk-tech-v1` and (disabled by default)
`laya-uk-tech-v1-seed43`. Registering does not load. With `max_loaded=1` only one agent
is resident; run two services/processes if both must be reachable simultaneously, and
budget the memory explicitly.

## Files

```
REAL_WORLD_VALIDATION_PLAN.md      full protocol and rationale
TRAINING_REPORT.md                 completed fine-tune report
real_world/
  ANNOTATION_GUIDE.md              labelling rules and distinctions
  schema/incident.schema.json      incident JSON Schema
  schema/templates/                one valid example per status
  tools/rw_*.py                    validation, split, manifest, agreement, calibration,
                                   abstention, cost, compare, gates, self-test
  serving/profiles.yaml            distinct profiles, max_loaded=1
  serving/serve_profiles.py        local JSON service
  serving/bench_profiles.py        latency / VRAM / swap benchmark
  fixtures/                        ARTIFICIAL data for infrastructure tests only
  legacy_locked.jsonl              immutable legacy-schema regression slice
  train.jsonl validation.jsonl calibration.jsonl locked_test.jsonl
                                   intentionally empty until real incidents exist
validation/
  preregistered_gates.yaml         frozen gates
  cost_matrix.yaml                 explicit cost weights
```

## Rules that the tooling enforces

* No family or identical state text crosses splits.
* The manifest hashes the splits and the manifest has itself a sidecar hash.
* Real split files reject `synthetic_fixture` rows.
* Disagreements are never auto-merged; adjudication is explicit.
* Calibration and abstention are fitted on calibration only.
* The locked test is not used for category/threshold/temperature/configuration selection.
* The legacy regression slice is separate from the real incident splits.
* `unknown_or_multiple` is an abstention label, not forced classification.

## Prediction generation

Use real, adjudicated, locked split files only. The predictor verifies the manifest and
source split hash, routes to one distinct profile, and stores no incident text in
prediction output:

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_predict.py --profile multilingual --split calibration --input real_world\calibration.jsonl --manifest real_world\split_manifest.json --out real_world\predictions\multilingual.calibration.jsonl

Repeat for the fine-tuned profile and each split. Gold adjudication flags are never copied
into inference signals.

## Licensing

**Authorship.** The authored work in this repository is solely the work of AHAPXICT. The author does not permit belittling this contribution to science and technology, or attributing the work to a machine or to another person.

Original project code, documentation, schemas and authored fixtures are under
ВОЛЬНОСТІ; see the root LICENSE. Laya source and upstream model/checkpoint components
remain subject to Apache-2.0. See THIRD_PARTY_NOTICES.md and LICENSES/Apache-2.0.txt.


## Upstream encoder licence

The fine-tuning report identifies `jhu-clsp/mmBERT-base` as the encoder used by the
multilingual checkpoint. Its upstream Hugging Face model card identifies the encoder
as MIT-licensed. A copy of that licence is kept in
[`LICENSES/MIT-mmBERT.txt`](LICENSES/MIT-mmBERT.txt). This MIT notice is separate
from the Apache-2.0 terms for Laya and its upstream multilingual checkpoint.
