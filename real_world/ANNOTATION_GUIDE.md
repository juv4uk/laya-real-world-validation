# Annotation guide — real-world Laya incidents

This guide is for people collecting and labelling **real** Ukrainian/English technical
incidents. The fixture records under `real_world/fixtures/` exist only to test the
tooling and are never valid training or evaluation incidents.

Schema: [`schema/incident.schema.json`](schema/incident.schema.json).
Tooling: [`tools/`](tools/).

## 1. What counts as one incident

An incident is one observed failure report, with evidence, for one system and version.
Two reports of the same underlying problem are two incidents in the same **family**,
not two families.

* `incident_id` is stable and never reused for a different incident.
* `family_id` groups incidents that share a root scenario (same bug, same customer
  issue, same postmortem). Families are whole units in every split, so a family is
  never divided between train, validation, calibration and locked test.
* `incident_created_at` is when the incident occurred or was first reported, not when
  it was ingested. Splitting is time-ordered within the family protocol.
* `source_system` is one of `Lazarus`, `FPC`, `FastPlaz`, `SENS`, `Windows`.
* `source_version` is the concrete version/build. "latest" is not a version.
* `language` is `uk`, `uk-en` (mixed Ukrainian/English), or `en`.

## 2. Evidence and redaction

`evidence` holds 1–32 short, verifiable fragments: compiler output, log lines, Device
Manager text, reproduction steps, or a textual description of a screenshot. It is not a
place for the whole log file.

Before a record is usable:

1. Replace credentials and tokens with `[REDACTED:TOKEN]`, `[REDACTED:PASSWORD]`, etc.
2. Replace emails, phone numbers, private IPs, home directories and usernames with
   `[REDACTED:PII]` / `[REDACTED:PATH]`.
3. Set `redaction.status` to `clean` or `redacted`, fill `reviewed_by`, `reviewed_at`,
   and list what was found in `redaction.findings`.
4. No external upload. Everything stays local.

`rw_validate.py` scans for tokens, passwords, keys, emails, private IPv4, phone-like
numbers, and user paths. A suspected match with `redaction.status: clean` is an error.

## 3. Independent annotation — never auto-merge

Every incident carries an `annotations` array. Each entry is one annotator's
independent judgement:

```
annotator_id, annotated_at, domain, failure, multi_cause, insufficient_info,
symptom_vs_root_cause, confidence, notes
```

* Annotators do not read each other's annotations before submitting.
* Annotations are never averaged, voted on, or overwritten.
* `status` moves `pending → independently_annotated → disagreement → adjudicated`
  (or `excluded`). A disagreement stays a disagreement until a separate
  `adjudication` record exists.
* `domain`/`failure` at the top level are **null until adjudication**. They are copied
  from the adjudication record, not merged from annotations.
* At least two independent annotations are required before adjudication.

`status` values:

| status | meaning |
|---|---|
| `pending` | ingested, no annotations yet |
| `independently_annotated` | ≥2 annotations, all agree, not yet adjudicated |
| `disagreement` | ≥2 annotations that actually differ |
| `adjudicated` | adjudication record present; top-level labels copied from it |
| `excluded` | not usable; `excluded_reason` is required |

## 4. The two labels

### `domain` — which subsystem is the direct source

| label | use when |
|---|---|
| `build_toolchain` | compile, link, package, build script, dependency resolution; no produced executable |
| `application_logic` | program logic: wrong result, unhandled exception, startup/init code, control flow |
| `user_interface` | GUI widgets, forms, event wiring, painting/repaint |
| `network` | DNS, TCP/IP, HTTP, proxy, connection establishment |
| `operating_system` | OS-level device/driver/permission/filesystem detection |
| `unknown_or_multiple` | abstention: evidence does not support one domain, or several compete |

### `failure` — which mechanism produced the failure

| label | use when |
|---|---|
| `build_failure` | build stops before producing a runnable executable |
| `initialization_failure` | executable starts but initialization/startup fails before the main flow |
| `runtime_failure` | a running, initialized program fails during operation |
| `event_handling_failure` | a GUI event is not delivered/handled (e.g. no `OnClick`) |
| `rendering_failure` | logic is correct but the UI does not paint/refresh |
| `connectivity_failure` | cannot connect: DNS, TCP, TLS, proxy, remote endpoint |
| `device_detection_failure` | the OS does not detect or expose a device |
| `unknown_or_multiple` | abstention: evidence does not support one mechanism, or several compete |

`unknown_or_multiple` is an abstention label, not a bin for "hard cases". Use it only
when the evidence genuinely cannot separate the causes. If a record is simply too thin
to label at all, set `insufficient_info: true` and consider `excluded`.

## 5. Distinctions you must actively check

These pairs are the point of the taxonomy. The evaluation audits each one.

| pair | question to ask |
|---|---|
| **build vs runtime** | Did any executable get produced and start? If not, it is build. If it started and later failed, it is runtime (or initialization). |
| **device vs connectivity** | Is the device missing/undetected by the OS, or is the device present but the path to a remote endpoint failing? |
| **GUI event vs application logic** | Is the GUI event missing (no handler call), or is the handler running and computing the wrong thing? |
| **symptom vs root cause** | Does `state` describe what the user sees (`symptom`), the underlying cause (`root_cause`), both (`mixed`), or is it unclear? Do not relabel a symptom as a cause just because the taxonomy has a matching bucket. |
| **single vs multiple cause** | Is there one independent cause, or do several independent causes plausibly contribute? |
| **insufficient information** | Can a careful annotator label this from the evidence alone? If not, `insufficient_info: true`. |

`multi_cause` and `insufficient_info` are adjudicated booleans, not tie-breakers. A
multi-cause incident may still receive a primary domain/failure if one cause dominates;
otherwise it receives `unknown_or_multiple` and is routed to review.

## 6. Agreement and adjudication

* Run `rw_agreement.py` after every annotation batch. It reports pairwise Cohen's
  kappa, nominal Krippendorff's alpha, a label-set Jaccard agreement, disagreement
  counts, and whether adjudication matched either annotator.
* Kappa is reported against a reference (default 0.60), but the threshold is **not**
  silently enforced: the adjudicator sees the number and the disagreements.
* Disagreements are adjudicated explicitly by a third person with a written rationale
  and references to the annotations considered. The adjudicator does not erase the
  independent annotations.
* Never adjudicate by majority vote. A 2–1 vote is not an adjudication.

## 7. Splitting and the locked test

* `rw_split.py` orders families by earliest incident time and holds out the latest
  families for locked test, then calibration, then validation.
* No family and no identical state text may cross splits. The manifest records the
  assignment, per-file SHA-256 hashes, the split seed and the protocol version.
* `legacy_locked.jsonl` is a separate, immutable legacy-schema regression slice. It is
  not real incident data and never enters the incident splits.
* Once `locked_test.jsonl` is fixed:
  * no category, threshold, temperature, prompt, or configuration selection on it;
  * calibration and abstention thresholds are fitted on `calibration.jsonl` only;
  * the locked test is evaluated once per frozen protocol version. Re-running the
    same frozen evaluation is allowed; changing the protocol requires a new version.

## 8. Suggested intake workflow

1. Collect a real incident and assign `incident_id` and `family_id`.
2. Write `state` (the user-visible report) and `evidence` (redacted fragments).
3. Set `status: pending`, both labels `null`, `redaction.status: clean`.
4. Run `rw_validate.py` on the intake file; fix redaction and schema errors.
5. Two annotators fill separate `annotations` entries and advance `status`.
6. Run `rw_agreement.py`; adjudicate disagreements into `adjudication`.
7. When you have enough adjudicated families, run `rw_split.py` to freeze a new split
   and manifest. Do not reuse an old protocol version for a changed split.
8. Fit calibration and abstention on `calibration.jsonl`; evaluate once on the locked
   test; evaluate the pre-registered gates.

## 9. What not to do

* Do not fill real splits with fixture or synthetic rows.
* Do not copy a real incident into two families or two splits.
* Do not "fix" a disagreement by editing one annotator's row.
* Do not choose labels by looking at model predictions.
* Do not tune anything on the locked test.
* Do not reuse the checkpoint's `choice:6-10` threshold as if it were validated here.
