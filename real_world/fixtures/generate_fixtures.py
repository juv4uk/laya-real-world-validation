"""Generate the synthetic *fixture* set used only to test the validation framework.

These records are NOT real incidents and must never be copied into
real_world/train.jsonl, validation.jsonl, calibration.jsonl or locked_test.jsonl.
Every row carries `record_origin: synthetic_fixture` and the splitter refuses to
write it into a real split unless `--allow-fixtures` is explicitly passed.

Run:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\fixtures\\generate_fixtures.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))

from rw_common import write_jsonl  # noqa: E402


def ann(annotator: str, when: str, domain: str, failure: str, multi: bool, insufficient: bool,
        svr: str, confidence: float, notes: str) -> Dict[str, Any]:
    return {
        "annotator_id": annotator,
        "annotated_at": when,
        "domain": domain,
        "failure": failure,
        "multi_cause": multi,
        "insufficient_info": insufficient,
        "symptom_vs_root_cause": svr,
        "confidence": confidence,
        "notes": notes,
    }


def base(incident: str, family: str, source: str, version: str, language: str,
         state: str, evidence: List[str], created: str, ingested: str) -> Dict[str, Any]:
    return {
        "schema_version": "1.0.0",
        "incident_id": incident,
        "family_id": family,
        "record_origin": "synthetic_fixture",
        "source_system": source,
        "source_version": version,
        "language": language,
        "state": state,
        "evidence": evidence,
        "annotator_id": "intake-fixture",
        "annotations": [],
        "status": "pending",
        "multi_cause": None,
        "insufficient_info": None,
        "symptom_vs_root_cause": None,
        "domain": None,
        "failure": None,
        "annotation_notes": "Synthetic fixture for framework tests only.",
        "adjudication": None,
        "excluded_reason": None,
        "redaction": {
            "status": "clean",
            "reviewed_by": "fixture-redactor",
            "reviewed_at": "2026-03-10T09:00:00Z",
            "findings": [],
        },
        "incident_created_at": created,
        "ingested_at": ingested,
    }


# family_id, source, version, language, domain, failure, svr, state seed, evidence, date,
# disagreeing second annotation (or None), final adjudication overrides (or None)
FAMILIES = [
    ("fx-build-ident", "Lazarus", "3.6", "uk", "build_toolchain", "build_failure", "root_cause",
     "Під час компіляції виникає помилка E2003 Identifier not found. Виконуваний файл EXE не створюється; програму ще не запускали.",
     ["E2003 Identifier not found", "Build stopped before linking", "No EXE produced"],
     "2026-01-05T10:00:00Z", None, None),
    ("fx-build-link", "FPC", "3.2.2", "uk-en", "build_toolchain", "build_failure", "root_cause",
     "На етапі linking отримуємо unresolved external symbol. Компіляція не завершується і executable не створено.",
     ["linker: undefined reference", "build failed at link step"],
     "2026-01-12T10:00:00Z", None, None),
    ("fx-init-config", "FastPlaz", "1.2", "uk", "application_logic", "initialization_failure", "root_cause",
     "Програма запускається, але під час читання config file виникає exception, і initialization не завершується до відкриття головного вікна.",
     ["startup exception while reading settings.ini", "main window never opened"],
     "2026-01-19T10:00:00Z", None, None),
    ("fx-runtime-div", "SENS", "0.9", "uk-en", "application_logic", "runtime_failure", "root_cause",
     "Під час runtime обчислення ділить на нуль, виникає exception, процес аварійно завершується після кількох хвилин роботи.",
     ["division by zero at runtime", "process terminated with exception"],
     "2026-01-26T10:00:00Z",
     ("application_logic", "event_handling_failure", "symptom"),
     ("application_logic", "runtime_failure", "root_cause")),
    ("fx-ui-click", "Lazarus", "3.6", "uk", "user_interface", "event_handling_failure", "root_cause",
     "У формі Lazarus кнопка Save видима, але натискання не викликає OnClick handler. Решта програми працює.",
     ["button visible, no OnClick", "rest of application responsive"],
     "2026-02-02T10:00:00Z",
     ("application_logic", "runtime_failure", "symptom"),
     ("user_interface", "event_handling_failure", "root_cause")),
    ("fx-net-dns", "Windows", "11 23H2", "en", "network", "connectivity_failure", "root_cause",
     "The computer is connected to the network, but DNS does not resolve the server hostname to an IP address and the connection fails.",
     ["DNS query returns no address", "TCP connect never starts"],
     "2026-02-09T10:00:00Z",
     ("operating_system", "device_detection_failure", "symptom"),
     ("network", "connectivity_failure", "root_cause")),
    ("fx-dev-usb", "Windows", "11 23H2", "uk-en", "operating_system", "device_detection_failure", "root_cause",
     "Windows не detected USB drive. Device Manager показує driver error; новий диск не з'являється.",
     ["Device Manager: driver error", "no removable disk appears"],
     "2026-02-16T10:00:00Z",
     ("network", "connectivity_failure", "symptom"),
     ("operating_system", "device_detection_failure", "root_cause")),
    ("fx-ui-render", "Lazarus", "3.6", "en", "user_interface", "rendering_failure", "root_cause",
     "All calculations finish correctly, but the form does not repaint after state changes; widgets keep the stale content.",
     ["data is correct", "Paint/Repaint not called"],
     "2026-02-23T10:00:00Z", None, None),
    ("fx-net-proxy", "FastPlaz", "1.2", "uk-en", "network", "connectivity_failure", "root_cause",
     "Proxy connection failed: request не доходить до server, TCP connect не встановлюється.",
     ["proxy CONNECT failed", "no route to target"],
     "2026-03-02T10:00:00Z", None, None),
    ("fx-ambiguous", "SENS", "0.9", "uk", "unknown_or_multiple", "unknown_or_multiple", "unclear",
     "У звіті одночасно згадано build error, network failure та завислий UI без подробиць; одну причину виділити неможливо.",
     ["report mixes build, network and UI symptoms", "no timestamps or error codes"],
     "2026-03-09T10:00:00Z", None, None),
]


def make_adjudicated() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for family, source, version, lang, domain, failure, svr, text, evidence, date, disagreement, final in FAMILIES:
        for n in (1, 2):
            incident = "%s-%02d" % (family.upper().replace("_", "-"), n)
            created = date.replace("T10:00:00Z", "T%02d:00:00Z" % (9 + n))
            ingested = date.replace("T10:00:00Z", "T%02d:30:00Z" % (11 + n))
            row = base(incident, family, source, version, lang, "%s (fixture case %d)" % (text, n),
                       evidence, created, ingested)
            multi = family == "fx-ambiguous" and n == 1
            insufficient = family == "fx-ambiguous" and n == 2
            row["annotations"] = [
                ann("annotator-a", created, domain, failure, multi, insufficient, svr, 0.9,
                    "Fixture annotation A."),
                ann("annotator-b", created, domain, failure, multi, insufficient, svr, 0.86,
                    "Fixture annotation B."),
            ]
            chosen = (domain, failure, svr)
            if disagreement is not None and n == 1:
                d_dom, d_fail, d_svr = disagreement
                row["annotations"][1] = ann("annotator-b", created, d_dom, d_fail, multi,
                                            insufficient, d_svr, 0.62,
                                            "Fixture disagreement deliberately injected.")
                chosen = final
            row["status"] = "adjudicated"
            row["multi_cause"] = multi
            row["insufficient_info"] = insufficient
            row["symptom_vs_root_cause"] = chosen[2]
            row["domain"] = chosen[0]
            row["failure"] = chosen[1]
            row["adjudication"] = {
                "adjudicator_id": "adjudicator-c",
                "adjudicated_at": ingested,
                "domain": chosen[0],
                "failure": chosen[1],
                "multi_cause": multi,
                "insufficient_info": insufficient,
                "symptom_vs_root_cause": chosen[2],
                "rationale": "Fixture adjudication; not a real expert decision.",
                "annotation_refs": ["annotator-a", "annotator-b"],
            }
            row["annotation_notes"] = "Fixture row for infrastructure tests only."
            rows.append(row)
    return rows


def make_extra() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []

    # Two pending incidents.
    for n in (1, 2):
        row = base("FX-PENDING-%02d" % n, "fx-pending-%02d" % n, "Windows", "11 23H2", "uk",
                   "Користувач повідомляє, що після оновлення щось не працює, але не надає подробиць.",
                   ["No error text supplied"], "2026-03-10T10:00:00Z", "2026-03-10T11:00:00Z")
        row["status"] = "pending"
        rows.append(row)

    # Two unresolved disagreements, kept separate until adjudication.
    for n in (1, 2):
        row = base("FX-DISAGREE-%02d" % n, "fx-disagree-%02d" % n, "Lazarus", "3.6", "uk",
                   "Після натискання кнопки вікно не оновлюється, але обчислення завершуються правильно.",
                   ["no repaint after click", "calculation result is correct"],
                   "2026-03-11T10:00:00Z", "2026-03-11T11:00:00Z")
        row["annotations"] = [
            ann("annotator-a", "2026-03-11T10:00:00Z", "user_interface", "rendering_failure",
                False, False, "root_cause", 0.72, "A says rendering."),
            ann("annotator-b", "2026-03-11T10:00:00Z", "user_interface", "event_handling_failure",
                False, False, "symptom", 0.61, "B says event handling."),
        ]
        row["status"] = "disagreement"
        rows.append(row)

    # Two excluded records with a reason.
    for n in (1, 2):
        row = base("FX-EXCLUDED-%02d" % n, "fx-excluded-%02d" % n, "SENS", "0.9", "uk",
                   "Фрагмент звіту містить лише заголовок без тексту помилки.",
                   ["Only a title was attached"], "2026-03-12T10:00:00Z", "2026-03-12T11:00:00Z")
        row["annotations"] = [
            ann("annotator-a", "2026-03-12T10:00:00Z", "unknown_or_multiple", "unknown_or_multiple",
                False, True, "unclear", 0.3, "No usable evidence."),
        ]
        row["status"] = "excluded"
        row["excluded_reason"] = "No usable evidence; fixture exclusion."
        rows.append(row)

    return rows


def main() -> int:
    rows = make_adjudicated() + make_extra()
    out = HERE / "demo_incidents.jsonl"
    write_jsonl(out, rows)
    print("wrote %s (%d fixture rows, synthetic_fixture=true)" % (out, len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
