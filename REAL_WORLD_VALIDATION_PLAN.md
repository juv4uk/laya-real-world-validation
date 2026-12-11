# Real-world validation plan for Laya 0.6.0

## 0. Scope and current status

**Goal.** Build a local, reproducible validation harness for real Ukrainian/English
technical incidents without training, fine-tuning, changing model weights, or
overwriting a stock checkpoint.

**What exists today.**

* A completed head-only fine-tune (`laya-uk-tech-v1`, seed 42) and a seed-43 control,
  preserved as research artifacts. Stock `multilingual` stays the general default.
* This validation scaffold: schema, annotation guide, split/manifest tooling, agreement
  analysis, external calibration, abstention, cost-sensitive evaluation, pre-registered
  gates, profile serving and benchmarks.
* Infrastructure tests on **artificial fixture data only**.

**What does not exist yet.**

* Zero real incidents. The paths `real_world/train.jsonl`, `validation.jsonl`,
  `calibration.jsonl` and `locked_test.jsonl` are not tracked in Git; `rw_split.py`
  creates them locally only from adjudicated `record_origin: real_incident` rows.
  These paths are ignored by Git so real incident records remain local.
* No real locked-test result, no real calibration fit, no real model-quality claim.
* No second training round. First collect data, then validate the existing checkpoints.

The prior synthetic experiment (36 test rows per task) is context, not evidence:

| result | stock | seed-42 fine-tune |
|---|---|---|
| domain accuracy | 0.611 | 0.694 |
| failure accuracy | 0.611 | 0.778 |
| failure macro-F1 | 0.560 | 0.727 |
| legacy-schema accuracy | 0.609 | 0.516 |

Only the seed-42 failure gain had a 95% bootstrap CI excluding zero. The legacy
regression is the main reason the fine-tune is not a drop-in replacement.

## 1. Two-profile architecture

| profile | source | role |
|---|---|---|
| `multilingual` | stock `multilingual` | general default, untouched |
| `laya-uk-tech-v1` | `artifacts/laya-multilingual-uk-tech-v1` (seed 42) | scoped research candidate |
| `laya-uk-tech-v1-seed43` | `artifacts/laya-multilingual-uk-tech-v1-seed43` | replication control, disabled by default |

Rules enforced by `real_world/serving/`:

* Distinct serving names. The fine-tune is never registered as `multilingual`, because
  `Router.register("multilingual", path)` would replace the stock source and unload it.
* `max_loaded=1`. The router keeps exactly one agent resident and evicts LRU on load.
  Registering both names does **not** mean both are resident.
* Simultaneous use requires separate processes/services with their own memory budget;
  a single 4 GB GPU cannot be assumed to hold both.
* Every swap is measured: cold load, warm-up, repeated inference p50/p95/mean,
  allocated/reserved/peak VRAM, and A→B→A swap time and peak memory.
* Seed 43 stays a control. It is not automatically promoted.

## 2. Incident schema and annotation

Schema: `real_world/schema/incident.schema.json`. Guide:
`real_world/ANNOTATION_GUIDE.md`.

Top-level fields:

```
schema_version, incident_id, family_id, record_origin, source_system, source_version,
language, state, evidence, annotator_id, annotations[], status,
multi_cause, insufficient_info, symptom_vs_root_cause, domain, failure,
annotation_notes, adjudication, excluded_reason, redaction,
incident_created_at, ingested_at
```

`annotations[]` entries stay independent: `annotator_id`, `annotated_at`, `domain`,
`failure`, `multi_cause`, `insufficient_info`, `symptom_vs_root_cause`, `confidence`,
`notes`. Top-level `domain`/`failure` are null until adjudication and are then copied
from the adjudication record.

Statuses: `pending`, `independently_annotated`, `disagreement`, `adjudicated`,
`excluded`. A disagreement is never auto-merged; adjudication is an explicit third-party
record with a rationale. The validator refuses a `disagreement` whose annotations
actually agree, and refuses `adjudicated` without an adjudication record.

Redaction: scanned for private keys, GitHub/OpenAI/HF/Slack tokens, bearer tokens,
password assignments, emails, phone-like numbers, private IPv4s, and Windows/Unix user
paths. A suspected secret with `redaction.status: clean` fails validation. No upload.

`unknown_or_multiple` is an abstention policy label, not forced classification. The
guide, not a majority vote, decides when it applies.

## 3. Agreement

`real_world/tools/rw_agreement.py` reports:

* pairwise Cohen's kappa when two annotators share incidents (per field);
* nominal Krippendorff's alpha for >2 annotators with missing values;
* mean pairwise Jaccard over the `{domain, failure}` label set, because an incident is
  inherently a two-label object and multi-cause incidents can attract more than one
  label;
* agreement/disagreement counts by status;
* how often the adjudicated label matched each independent annotator;
* an ambiguity audit covering symptom-vs-root-cause, build-vs-runtime,
  device-vs-connectivity, GUI-event-vs-logic, single-vs-multiple-cause, and
  insufficient-information counts.

Kappa is reported next to a reference (default 0.60), never silently enforced. Small
samples make kappa unstable; the plan is to report it and adjudicate, not to optimize it.

## 4. Split protocol and the locked test

`rw_split.py`:

1. validates every intake row;
2. requires adjudication (or routes unresolved rows to `unresolved.jsonl`);
3. groups whole `family_id` clusters;
4. orders families by earliest `incident_created_at`;
5. holds out the latest families for `locked_test`, then `calibration`, then
   `validation`; the rest is `train`;
6. writes the four splits plus `excluded.jsonl` / `unresolved.jsonl`;
7. builds and locks `split_manifest.json`.

The manifest records `protocol_version`, split seed, source path and hash, per-file
SHA-256, row counts, family→split assignment, per-incident timestamps, split assignment
and state hashes, plus a sidecar SHA-256 of the manifest itself. `rw_manifest.py
--verify` fails on any file change, family/state leak across splits, duplicate incident,
or unlocked manifest.

`legacy_locked.jsonl` is a byte-identical immutable snapshot of
`data/legacy_regression.jsonl` with its own hash and metadata. It is a legacy-schema
regression slice, not incident data, and never enters the four splits.

Locked-test policy:

* after locking, no category, threshold, temperature, prompt or configuration selection
  on the locked test;
* calibration and abstention are fitted on `calibration.jsonl` only;
* the locked test is evaluated once per frozen protocol version;
* any change to metrics, thresholds or split is a new `protocol_version` and a new
  manifest, registered before evaluation.

## 5. Calibration

The checkpoint's temperature is keyed by question type/option bucket. `domain` (6
options) and `failure` (8 options) are both Laya `choice` questions, so they share the
`choice:6-10` bucket. The shipped value (`1.5278`) and the abstention threshold
(`choice:6-10 = 1.0`) are **not** reused as validated evidence.

`rw_calibration.py` fits a separate post-hoc temperature per task on
`calibration.jsonl`, externally, without editing `site-packages` or the checkpoint:

```
p'_i = softmax(log(p_i) / T_task)
```

Preserved per row: raw `probabilities`, raw `logits` when available, raw
`answer_confidence`, calibrated probabilities/confidence, temperatures, calibration
dataset hash, profile and protocol version.

Reports: ECE, Brier (top-1 and multiclass), NLL, calibration curves, confident errors,
and family-level bootstrap CIs for ECE/Brier/NLL and for the paired calibrated-minus-raw
difference. Raw values are never overwritten.

## 6. Abstention / decision gate

`rw_abstain.py` fits on calibration for a pre-registered `target_error` and
`min_coverage`, then freezes the policy. Outcomes:

| outcome | trigger |
|---|---|
| `accepted` | confidence and entropy pass, no ambiguity/conflict signal |
| `needs_review` | calibrated confidence below threshold, entropy above cutoff, or symptom/root ambiguity |
| `insufficient_information` | evidence sufficiency signal is false |
| `multiple_causes` | explicit multi-cause signal, large runner-up mass, or `unknown_or_multiple` |
| `conflicting_predictions` | predicted failure label is incompatible with the predicted domain |

Signals: calibrated per-task confidence (primary), normalized predictive entropy
(secondary trigger only), evidence sufficiency, cross-task contradiction, second-label
mass, and explicit symptom-vs-root-cause ambiguity (neither choice head predicts it, so
it must come from intake or review).

Entropy is **not** claimed to be sufficient for reliable abstention. The report records
calibration selective risk and coverage, then on the locked test measures coverage,
selective accuracy, selective risk, accepted errors, and human-review count. It never
re-tunes on the locked test.

## 7. Cost-sensitive evaluation

`validation/cost_matrix.yaml` defines explicit costs:

* confident wrong diagnosis: 25
* ordinary wrong diagnosis: 5
* `needs_review`: 1.5
* `insufficient_information`: 1.0
* `multiple_causes` / `conflicting_predictions`: 1.5
* correct classification: 0

`rw_cost.py` reports total cost, cost per incident, confident-error count/rate,
unnecessary-review rate (reviews spent on incidents the model got right), and missed
critical errors (build↔runtime, device↔connectivity, UI-event↔logic), separately from
accuracy and macro-F1. Costs are policy weights, not currency; changing them after the
locked test is fixed requires a new protocol version.

## 8. Comparison and gates

`rw_compare.py` pairs the two profiles on the same incidents and bootstraps **whole
families**. It reports accuracy, macro-F1 and calibrated ECE deltas with 95% CIs, the
English-subset delta, and cost/confident-error differences. `rw_gates.py` evaluates the
frozen gates in `validation/preregistered_gates.yaml`:

1. failure macro-F1 paired CI lower bound > 0;
2. domain macro-F1 non-inferiority, CI lower bound ≥ −0.02;
3. English degradation ≤ 3 percentage points;
4. legacy-schema degradation ≤ 2 percentage points;
5. calibrated ECE no worse than baseline (paired delta CI upper bound ≤ 0.02);
6. confident-error gate (fine ≤ base and ≤ 5%);
7. abstention contract met with `target_error=0.10`, `min_coverage=0.40`.

The evaluator returns `pass` / `fail` / `not_evaluated`; a missing real dataset makes a
gate `not_evaluated`, not a pass. The manifest hash in the preregistration is filled at
lock time and checked later.

## 9. Latency and memory

`real_world/serving/bench_profiles.py` measures, per profile:

* cold load time with nothing resident;
* warm-up excluded from percentiles;
* repeated inference p50/p95/mean/min/max;
* allocated, reserved, peak-allocated and peak-reserved VRAM, free/total;
* unload/reload A→B and B→A, with forward/back swap time and peak memory.

On the GTX 1050 Ti 4 GB, one checkpoint previously peaked around 1510 MiB. Two
simultaneous profiles were not validated and are not assumed safe.

## 10. How to start collecting real incidents

1. Copy `real_world/schema/incident.schema.json` into your intake tooling.
2. Create a local `real_world/intake.jsonl` with `status: pending` rows for real
   incidents and evidence, redacted before ingestion.
3. Validate:

   ```
   .\.venv-cu126\Scripts\python.exe real_world\tools\rw_validate.py \
       --file real_world/intake.jsonl --real-only
   ```

4. Two annotators fill independent annotations; run `rw_agreement.py`.
5. Adjudicate disagreements into explicit `adjudication` records.
6. When enough families are adjudicated, run `rw_split.py` with `--require-real` to
   create and lock the four splits and the manifest.
7. Fit calibration on `calibration.jsonl`; fit abstention on `calibration.jsonl`; then
   evaluate the locked test once with the frozen gates.
8. Keep the machine-readable reports under `real_world/reports/` next to the manifest
   and gate hash.

Until steps 1–6 are done with real incidents, every number produced by this scaffold is
an infrastructure result, not a model-quality result.
