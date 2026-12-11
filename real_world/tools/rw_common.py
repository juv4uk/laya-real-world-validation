"""Shared primitives for the Laya real-world validation framework.

No model, no GPU and no network are used here. Everything is local file handling,
JSON-Schema validation, redaction scanning and small statistics helpers.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import yaml

ROOT = Path(__file__).resolve().parents[2]
RW = ROOT / "real_world"
SCHEMA_PATH = RW / "schema" / "incident.schema.json"
PROTOCOL_VERSION = "rwv-1.0.0"

with open(SCHEMA_PATH, encoding="utf-8") as _f:
    INCIDENT_SCHEMA = json.load(_f)

DOMAIN_LABELS = list(INCIDENT_SCHEMA["$defs"]["domain"]["enum"])
FAILURE_LABELS = list(INCIDENT_SCHEMA["$defs"]["failure"]["enum"])
SOURCE_SYSTEMS = list(INCIDENT_SCHEMA["properties"]["source_system"]["enum"])
LANGUAGES = list(INCIDENT_SCHEMA["properties"]["language"]["enum"])
STATUSES = list(INCIDENT_SCHEMA["properties"]["status"]["enum"])

# Failure -> plausible domains. Used only by the abstention consistency gate; a mismatch
# is a review signal, not an automatic relabel.
FAILURE_DOMAIN_COMPAT = {
    "build_failure": {"build_toolchain"},
    "initialization_failure": {"application_logic", "user_interface"},
    "runtime_failure": {"application_logic"},
    "event_handling_failure": {"user_interface"},
    "rendering_failure": {"user_interface"},
    "connectivity_failure": {"network"},
    "device_detection_failure": {"operating_system"},
    "unknown_or_multiple": set(DOMAIN_LABELS),
}


class SchemaError(ValueError):
    def __init__(self, errors: Sequence[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


# ---------------------------------------------------------------------------
# Minimal JSON-Schema validator for the subset this repository's schema uses.
# The installed environment has no `jsonschema` package, so the schema is still
# the source of truth here rather than being replaced by ad-hoc checks.
# ---------------------------------------------------------------------------
def _type_ok(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    return False


def _resolve(root: Mapping[str, Any], ref: str) -> Mapping[str, Any]:
    if not ref.startswith("#/"):
        raise ValueError("only local $ref is supported, got %r" % ref)
    node: Any = root
    for part in ref[2:].split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def _validate(value: Any, schema: Mapping[str, Any], root: Mapping[str, Any],
              path: str, errors: List[str]) -> None:
    if "$ref" in schema:
        _validate(value, _resolve(root, schema["$ref"]), root, path, errors)
        return
    if "anyOf" in schema:
        branch_errors = []
        for branch in schema["anyOf"]:
            local: List[str] = []
            _validate(value, branch, root, path, local)
            if not local:
                return
            branch_errors.append(" | ".join(local))
        errors.append("%s: does not match any allowed shape (%s)" % (path, "; ".join(branch_errors)))
        return
    if "allOf" in schema:
        for branch in schema["allOf"]:
            _validate(value, branch, root, path, errors)
        return
    if "const" in schema and value != schema["const"]:
        errors.append("%s: expected const %r" % (path, schema["const"]))
        return
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %r is not one of %r" % (path, value, schema["enum"]))
        return
    expected = schema.get("type")
    if expected is not None:
        options = expected if isinstance(expected, list) else [expected]
        if not any(_type_ok(value, opt) for opt in options):
            errors.append("%s: expected type %s, got %s" % (path, options, type(value).__name__))
            return
    if isinstance(value, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in value:
                errors.append("%s: missing required property %r" % (path, key))
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            child = "%s.%s" % (path, key)
            if key in props:
                _validate(item, props[key], root, child, errors)
            elif extra is False:
                errors.append("%s: unexpected property %r" % (path, key))
            elif isinstance(extra, dict):
                _validate(item, extra, root, child, errors)
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append("%s: has %d items, minimum is %d" % (path, len(value), schema["minItems"]))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append("%s: has %d items, maximum is %d" % (path, len(value), schema["maxItems"]))
        if schema.get("uniqueItems"):
            seen = set()
            for item in value:
                key = json.dumps(item, sort_keys=True, ensure_ascii=False)
                if key in seen:
                    errors.append("%s: duplicate array item" % path)
                seen.add(key)
        if "items" in schema:
            for i, item in enumerate(value):
                _validate(item, schema["items"], root, "%s[%d]" % (path, i), errors)
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append("%s: length %d is below minimum %d" % (path, len(value), schema["minLength"]))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append("%s: length %d exceeds maximum %d" % (path, len(value), schema["maxLength"]))
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append("%s: does not match pattern %r" % (path, schema["pattern"]))
        if schema.get("format") == "date-time":
            try:
                datetime_from_iso(value)
            except ValueError:
                errors.append("%s: invalid RFC3339 date-time %r" % (path, value))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append("%s: %r is below minimum %r" % (path, value, schema["minimum"]))
        if "maximum" in schema and value > schema["maximum"]:
            errors.append("%s: %r exceeds maximum %r" % (path, value, schema["maximum"]))


# ---------------------------------------------------------------------------
# Redaction / secret scanning
# ---------------------------------------------------------------------------
PII_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("openai_token", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("huggingface_token", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}")),
    ("password_assignment", re.compile(
        r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token)\b"
        r"\s*[:=]\s*[^\s,;]{4,}")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("windows_user_path", re.compile(r"(?i)\b[A-Z]:\\Users\\[^\\\s\"']+")),
    ("unix_user_path", re.compile(r"(?i)(?:^|\s)/(?:home|Users)/[^/\s\"']+")),
    ("private_ipv4", re.compile(
        r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|"
        r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")),
    ("phone_like", re.compile(r"(?<!\d)(?:\+?38)?0\d{9}(?!\d)")),
]

# A "password: <redacted>" placeholder is expected to remain readable. Scan the whole row
# after redaction, so placeholders do not trip the scanner.
REDACTION_PLACEHOLDER = re.compile(r"\[REDACTED:[A-Z_]+]")


def scan_pii(value: Any) -> List[Dict[str, str]]:
    """Return every suspected secret/PII match in a string or nested JSON value."""
    findings: List[Dict[str, str]] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, str):
            cleaned = REDACTION_PLACEHOLDER.sub("", node)
            for name, pattern in PII_PATTERNS:
                for match in pattern.finditer(cleaned):
                    findings.append({"kind": name, "path": path, "match": match.group(0)[:160]})
        elif isinstance(node, dict):
            for key, item in node.items():
                walk(item, "%s.%s" % (path, key) if path else str(key))
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, "%s[%d]" % (path, i))

    walk(value, "")
    return findings


def validate_record(row: Mapping[str, Any]) -> List[str]:
    errors: List[str] = []
    _validate(row, INCIDENT_SCHEMA, INCIDENT_SCHEMA, "record", errors)
    if errors:
        return errors

    status = row["status"]
    anns = row["annotations"]
    adj = row["adjudication"]
    top = (row["domain"], row["failure"])

    if len({a["annotator_id"] for a in anns}) != len(anns):
        errors.append("annotations: annotator_id values must be unique per incident")
    if adj is not None:
        refs = set(adj["annotation_refs"])
        known = {a["annotator_id"] for a in anns}
        missing = sorted(refs - known)
        if missing:
            errors.append("adjudication.annotation_refs: unknown annotator ids %r" % missing)

    if status == "pending":
        if anns:
            errors.append("pending: annotations must be empty")
        if adj is not None or top != (None, None):
            errors.append("pending: labels and adjudication must stay null")
    elif status == "independently_annotated":
        if len(anns) < 2:
            errors.append("independently_annotated: needs at least two annotations")
        if adj is not None or top != (None, None):
            errors.append("independently_annotated: adjudication and top-level labels must be null")
    elif status == "disagreement":
        if len(anns) < 2:
            errors.append("disagreement: needs at least two annotations")
        if adj is not None or top != (None, None):
            errors.append("disagreement: adjudication and top-level labels must be null")
        if len(anns) >= 2:
            keys = ("domain", "failure", "multi_cause", "insufficient_info", "symptom_vs_root_cause")
            if all(anns[0][k] == a[k] for a in anns[1:] for k in keys):
                errors.append("disagreement: annotations do not actually disagree")
    elif status == "adjudicated":
        if adj is None:
            errors.append("adjudicated: adjudication is required")
        if len(anns) < 2:
            errors.append("adjudicated: needs at least two independent annotations")
        if top != (None, None):
            if top[0] is None or top[1] is None:
                errors.append("adjudicated: both domain and failure must be set")
            elif adj is not None and top != (adj["domain"], adj["failure"]):
                errors.append("adjudicated: top-level labels must match adjudication")
        elif adj is not None:
            errors.append("adjudicated: top-level labels must be copied from adjudication")
        if adj is not None:
            for k in ("multi_cause", "insufficient_info", "symptom_vs_root_cause"):
                if row[k] != adj[k]:
                    errors.append("adjudicated: top-level %s must match adjudication" % k)
    elif status == "excluded":
        if not row["excluded_reason"]:
            errors.append("excluded: excluded_reason must be non-empty")

    findings = scan_pii({k: v for k, v in row.items() if k != "redaction"})
    if findings and row["redaction"]["status"] != "redacted":
        errors.append("redaction: %d suspected secret/PII match(es) but status is %r"
                      % (len(findings), row["redaction"]["status"]))
    if row["redaction"]["status"] == "redacted" and not row["redaction"]["findings"]:
        errors.append("redaction: status is redacted but findings is empty")
    return errors


def assert_valid_record(row: Mapping[str, Any]) -> None:
    errors = validate_record(row)
    if errors:
        raise SchemaError(errors)


# ---------------------------------------------------------------------------
# IO / hashing / time
# ---------------------------------------------------------------------------
def datetime_from_iso(text: str) -> _dt.datetime:
    cleaned = text.strip().replace("Z", "+00:00")
    dt = _dt.datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_dt.timezone.utc)
    return dt.astimezone(_dt.timezone.utc)


def utcnow() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_jsonl(path: os.PathLike[str] | str) -> List[Dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with p.open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError("%s:%d: invalid JSON: %s" % (p, lineno, exc)) from exc
            if not isinstance(value, dict):
                raise ValueError("%s:%d: JSONL row must be an object" % (p, lineno))
            rows.append(value)
    return rows


def write_jsonl(path: os.PathLike[str] | str, rows: Iterable[Mapping[str, Any]]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)
    atomic_write_text(p, text)


def write_json(path: os.PathLike[str] | str, value: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(p, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def atomic_write_text(path: os.PathLike[str] | str, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix="." + p.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def sha256_file(path: os.PathLike[str] | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_yaml(path: os.PathLike[str] | str) -> Any:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_yaml(path: os.PathLike[str] | str, value: Any) -> None:
    atomic_write_text(path, yaml.safe_dump(value, allow_unicode=True, sort_keys=False))


def validate_jsonl_file(path: os.PathLike[str] | str, *, require_adjudicated: bool = False,
                        allow_fixtures: bool = True) -> Dict[str, Any]:
    """Validate every row in a JSONL file and return a compact summary."""
    rows = read_jsonl(path)
    errors: List[str] = []
    seen: set[str] = set()
    families: Dict[str, set[str]] = {}
    for i, row in enumerate(rows, 1):
        label = "%s:%d" % (path, i)
        try:
            errs = validate_record(row)
        except Exception as exc:  # schema shape that the validator itself cannot traverse
            errs = ["%s: %s" % (label, exc)]
        errors.extend("%s: %s" % (label, e) for e in errs)
        incident_id = row.get("incident_id")
        if incident_id in seen:
            errors.append("%s: duplicate incident_id %r" % (label, incident_id))
        seen.add(incident_id)
        families.setdefault(str(row.get("family_id")), set()).add(str(row.get("split", "")))
        if not allow_fixtures and row.get("record_origin") != "real_incident":
            errors.append("%s: non-real record_origin %r in a real split"
                          % (label, row.get("record_origin")))
        if require_adjudicated and row.get("status") != "adjudicated":
            errors.append("%s: status is %r, expected adjudicated" % (label, row.get("status")))
    if errors:
        raise SchemaError(errors)
    return {"path": str(path), "rows": len(rows), "families": len({r["family_id"] for r in rows})}


# ---------------------------------------------------------------------------
# Small numeric helpers shared by calibration, abstention and cost evaluation
# ---------------------------------------------------------------------------
def safe_div(a: float, b: float) -> float:
    return float(a) / float(b) if b else 0.0


def normalized_entropy(probs: Sequence[float]) -> float:
    p = [max(0.0, float(x)) for x in probs]
    total = sum(p)
    if total <= 0:
        return 1.0
    p = [x / total for x in p]
    k = len(p)
    if k < 2:
        return 0.0
    h = -sum(x * math.log(x) for x in p if x > 0)
    return float(h / math.log(k))


def top_confidence(probs: Mapping[str, float]) -> Tuple[str, float]:
    if not probs:
        raise ValueError("empty probability map")
    key = max(probs, key=lambda k: float(probs[k]))
    return key, float(probs[key])


def cohen_kappa(a: Sequence[Any], b: Sequence[Any]) -> float:
    if len(a) != len(b) or not a:
        raise ValueError("cohen_kappa needs two equally sized, non-empty sequences")
    labels = sorted(set(a) | set(b), key=str)
    idx = {lab: i for i, lab in enumerate(labels)}
    mat = [[0] * len(labels) for _ in labels]
    for x, y in zip(a, b):
        mat[idx[x]][idx[y]] += 1
    n = len(a)
    po = sum(mat[i][i] for i in range(len(labels))) / n
    pe = sum((sum(mat[i]) / n) * (sum(mat[j][i] for j in range(len(labels))) / n)
             for i in range(len(labels)))
    return 1.0 if pe == 1.0 else (po - pe) / (1.0 - pe)


def krippendorff_alpha_nominal(units: Sequence[Sequence[Any]]) -> float:
    """Nominal Krippendorff alpha with missing values allowed per unit."""
    filtered = [list(u) for u in units if len(u) >= 2]
    if not filtered:
        raise ValueError("krippendorff_alpha_nominal needs at least one unit with two values")
    value_counts: Dict[Any, int] = {}
    for unit in filtered:
        for value in unit:
            value_counts[value] = value_counts.get(value, 0) + 1
    n_total = sum(value_counts.values())
    if n_total < 2:
        return 1.0
    do_num = 0.0
    do_den = 0
    for unit in filtered:
        m = len(unit)
        for i in range(m):
            for j in range(m):
                if i != j:
                    do_num += 0.0 if unit[i] == unit[j] else 1.0
        do_den += m * (m - 1)
    do = do_num / do_den if do_den else 0.0
    de = (n_total * n_total - sum(c * c for c in value_counts.values())) / (n_total * (n_total - 1))
    return 1.0 if de == 0 else 1.0 - do / de


def wilson_interval(successes: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((centre - margin) / denom, (centre + margin) / denom)
