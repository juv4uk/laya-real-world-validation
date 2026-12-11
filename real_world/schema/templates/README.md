# Schema templates

One syntactically valid, schema-passing example per `status`. They are derived from the
artificial fixtures, so `record_origin` is `synthetic_fixture`: use them to see the shape
only. Real intake rows must set `record_origin: real_incident` and must never be copied
from a fixture unchanged.

| file | status | notes |
|---|---|---|
| `pending.json` | `pending` | no annotations, labels null |
| `independently_annotated.json` | `independently_annotated` | ≥2 agreeing annotations, labels still null |
| `disagreement.json` | `disagreement` | ≥2 annotations that differ, labels still null, no adjudication |
| `adjudicated.json` | `adjudicated` | adjudication present, top-level labels copied from it |
| `excluded.json` | `excluded` | `excluded_reason` set |

Validate a record with `rw_common.validate_record` or wrap it in a one-line `.jsonl` and
run `tools/rw_validate.py --file <file>`.
