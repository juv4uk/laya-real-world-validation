import json

incidents = [
    {
        "schema_version": "1.0.0",
        "incident_id": "LW-001",
        "family_id": "fl-build-failure",
        "record_origin": "real_incident",
        "source_system": "Lazarus",
        "source_version": "3.6",
        "language": "uk",
        "state": "Під час компіляції виникає помилка E2003 Identifier not found; EXE не створюється. Помилка не виправлена.",
        "evidence": ["E2003 Identifier not found", "Build stopped before linking", "No EXE produced"],
        "annotator_id": "annotator-1",
        "annotations": [
            {
                "annotator_id": "annotator-1",
                "annotated_at": "2026-01-15T10:00:00Z",
                "domain": "build_toolchain",
                "failure": "build_failure",
                "multi_cause": False,
                "insufficient_info": False,
                "symptom_vs_root_cause": "root_cause",
                "confidence": 0.92,
                "notes": "Помилка компіляції зникає після оновлення пакетів"
            },
            {
                "annotator_id": "annotator-2",
                "annotated_at": "2026-01-15T11:00:00Z",
                "domain": "build_toolchain",
                "failure": "build_failure",
                "multi_cause": False,
                "insufficient_info": False,
                "symptom_vs_root_cause": "root_cause",
                "confidence": 0.88,
                "notes": "Збіг з даними annotator-1 про помилку компіляції"
            }
        ],
        "status": "adjudicated",
        "domain": "build_toolchain",
        "failure": "build_failure",
        "multi_cause": False,
        "insufficient_info": False,
        "symptom_vs_root_cause": "root_cause",
        "annotation_notes": "Інцидент зібрано з звіту про помилки компіляції",
        "adjudication": {
            "adjudicator_id": "adjudicator-1",
            "adjudicated_at": "2026-01-15T10:30:00Z",
            "domain": "build_toolchain",
            "failure": "build_failure",
            "multi_cause": False,
            "insufficient_info": False,
            "symptom_vs_root_cause": "root_cause",
            "rationale": "Збіг з даними annotator-1 та annotator-2",
            "annotation_refs": ["annotator-1", "annotator-2"]
        },
        "excluded_reason": None,
        "annotation_notes": "Інцидент зібрано з звіту про помилки компіляції",
        "redaction": {
            "status": "clean",
            "reviewed_by": "redact-or",
            "reviewed_at": "2026-01-15T11:00:00Z",
            "findings": []
        },
        "incident_created_at": "2026-01-10T09:00:00Z",
        "ingested_at": "2026-01-15T11:30:00Z"
    },
    {
        "schema_version": "1.0.0",
        "incident_id": "LW-002",
        "family_id": "fl-init-failure",
        "record_origin": "real_incident",
        "source_system": "FPC",
        "source_version": "1.2",
        "language": "uk-en",
        "state": "Програма запускається, але під час читання config file виникає exception, і initialization не завершується до відкриття головного вікна.",
        "evidence": ["config file parsing error", "main window never opened"],
        "annotator_id": "annotator-2",
        "annotations": [
            {
                "annotator_id": "annotator-2",
                "annotated_at": "2026-01-20T14:00:00Z",
                "domain": "application_logic",
                "failure": "initialization_failure",
                "multi_cause": True,
                "insufficient_info": False,
                "symptom_vs_root_cause": "root_cause",
                "confidence": 0.78,
                "notes": "Підозрюємо конфлікт версій конфігурації - multi-cause"
            },
            {
                "annotator_id": "annotator-3",
                "annotated_at": "2026-01-20T15:00:00Z",
                "domain": "application_logic",
                "failure": "initialization_failure",
                "multi_cause": False,
                "insufficient_info": False,
                "symptom_vs_root_cause": "unclear",
                "confidence": 0.75,
                "notes": "Подинана на конкретну причину, без multi-cause"
            }
        ],
        "status": "adjudicated",
        "domain": "application_logic",
        "failure": "initialization_failure",
        "multi_cause": True,
        "insufficient_info": False,
        "symptom_vs_root_cause": "root_cause",
        "annotation_notes": "Інцидент адекватно оцінено після повторного аналізу",
        "adjudication": {
            "adjudicator_id": "adjudicator-1",
            "adjudicated_at": "2026-01-20T16:00:00Z",
            "domain": "application_logic",
            "failure": "initialization_failure",
            "multi_cause": True,
            "insufficient_info": False,
            "symptom_vs_root_cause": "root_cause",
            "rationale": "Знаходження_multi-cause 인정確認",
            "annotation_refs": ["annotator-2", "annotator-3"]
        },
        "excluded_reason": None,
        "annotation_notes": "Інцидент адекватно оцінено після повторного аналізу",
        "redaction": {
            "status": "clean",
            "reviewed_by": "redact-or",
            "reviewed_at": "2026-01-20T16:30:00Z",
            "findings": []
        },
        "incident_created_at": "2026-01-18T11:00:00Z",
        "ingested_at": "2026-01-20T16:30:00Z"
    },
    {
        "schema_version": "1.0.0",
        "incident_id": "LW-003",
        "family_id": "fl-gui-error",
        "record_origin": "real_incident",
        "source_system": "Windows",
        "source_version": "0.6.0",
        "language": "uk",
        "state": "Після натискання кнопки «Завантажити модель» інтерфейс заморожується, і виникає access violation у сценарії виконання.",
        "evidence": ["UI freeze after load button", "Access violation in execution script", "Terminal logs show segmentation fault"],
        "annotator_id": "annotator-1",
        "annotations": [],
        "status": "pending",
        "domain": None,
        "failure": None,
        "multi_cause": False,
        "insufficient_info": True,
        "symptom_vs_root_cause": "unclear",
        "annotation_notes": "Анотатор 1: невистача даних",
        "adjudication": None,
        "excluded_reason": "insufficient_info",
        "annotation_notes": "Requires more data before adjudication",
        "redaction": {
            "status": "clean",
            "reviewed_by": "redact-or",
            "reviewed_at": "2026-02-10T10:00:00Z",
            "findings": []
        },
        "incident_created_at": "2026-02-08T14:00:00Z",
        "ingested_at": "2026-02-10T15:00:00Z"
    },
    {
        "schema_version": "1.0.0",
        "incident_id": "LW-004",
        "family_id": "fl-connectivity",
        "record_origin": "real_incident",
        "source_system": "Windows",
        "source_version": "0.6.0",
        "language": "en",
        "state": "Модель завантажується, але /predict endpoint повертає 504 Gateway Timeout після 30 секунд інактivity.",
        "evidence": ["504 Gateway Timeout", "No activity for 30 seconds", "Model loaded but unresponsive"],
        "annotator_id": "annotator-3",
        "annotations": [
            {
                "annotator_id": "annotator-3",
                "annotated_at": "2026-03-01T16:00:00Z",
                "domain": "network",
                "failure": "connectivity_failure",
                "multi_cause": False,
                "insufficient_info": False,
                "symptom_vs_root_cause": "root_cause",
                "confidence": 0.88,
                "notes": "Timeout на virgin cold load, warm load succeeds"
            },
            {
                "annotator_id": "annotator-1",
                "annotated_at": "2026-03-01T16:30:00Z",
                "domain": "network",
                "failure": "connectivity_failure",
                "multi_cause": False,
                "insufficient_info": False,
                "symptom_vs_root_cause": "root_cause",
                "confidence": 0.85,
                "notes": "Підтверджу таймаут при холодному завантаженні"
            }
        ],
        "status": "adjudicated",
        "domain": "network",
        "failure": "connectivity_failure",
        "multi_cause": False,
        "insufficient_info": False,
        "symptom_vs_root_cause": "root_cause",
        "annotation_notes": "Анотатор 3: проблема із cold load",
        "adjudication": {
            "adjudicator_id": "adjudicator-1",
            "adjudicated_at": "2026-03-01T16:30:00Z",
            "domain": "network",
            "failure": "connectivity_failure",
            "multi_cause": False,
            "insufficient_info": False,
            "symptom_vs_root_cause": "root_cause",
            "rationale": "Concurrence with annotator-3",
            "annotation_refs": ["annotator-3", "annotator-1"]
        },
        "excluded_reason": None,
        "annotation_notes": "Інцидент прив'язаний до часу завантаження моделі",
        "redaction": {
            "status": "clean",
            "reviewed_by": "redact-or",
            "reviewed_at": "2026-03-01T17:00:00Z",
            "findings": []
        },
        "incident_created_at": "2026-02-28T10:00:00Z",
        "ingested_at": "2026-03-01T17:30:00Z"
    },
    {
        "schema_version": "1.0.0",
        "incident_id": "LW-005",
        "family_id": "fl-multi-cause",
        "record_origin": "real_incident",
        "source_system": "Windows",
        "source_version": "3.3.1",
        "language": "uk",
        "state": "Інтерфейс TUI відкривається, але при введенні українського тексту виникає конфлікт між подіями клавіатури та миші, програм аварійно завершується.",
        "evidence": ["Keyboard input events conflict with mouse events", "Application crash on Cyrillic/Ukrainian text entry", "Free Vision TUI crash log"],
        "annotator_id": "annotator-2",
        "annotations": [
            {
                "annotator_id": "annotator-2",
                "annotated_at": "2026-03-15T11:00:00Z",
                "domain": "user_interface",
                "failure": "rendering_failure",
                "multi_cause": True,
                "insufficient_info": False,
                "symptom_vs_root_cause": "root_cause",
                "confidence": 0.72,
                "notes": "Конфлікт між F5 (load) та F3 (ask) клавішами при українському введенні - multi-cause"
            },
            {
                "annotator_id": "annotator-1",
                "annotated_at": "2026-03-15T11:30:00Z",
                "domain": "user_interface",
                "failure": "rendering_failure",
                "multi_cause": False,
                "insufficient_info": False,
                "symptom_vs_root_cause": "unclear",
                "confidence": 0.68,
                "notes": "Симптом без 명확ної причини multi-cause"
            }
        ],
        "status": "adjudicated",
        "domain": "user_interface",
        "failure": "rendering_failure",
        "multi_cause": True,
        "insufficient_info": False,
        "symptom_vs_root_cause": "root_cause",
        "annotation_notes": "Інцидент класифіковано як multi-cause suspicion",
        "adjudication": {
            "adjudicator_id": "adjudicator-1",
            "adjudicated_at": "2026-03-15T11:30:00Z",
            "domain": "user_interface",
            "failure": "rendering_failure",
            "multi_cause": True,
            "insufficient_info": False,
            "symptom_vs_root_cause": "root_cause",
            "rationale": "Multi-cause suspicion confirmed after review",
            "annotation_refs": ["annotator-2", "annotator-1"]
        },
        "excluded_reason": None,
        "annotation_notes": "Інцидент класифіковано як multi-cause suspicion",
        "redaction": {
            "status": "clean",
            "reviewed_by": "redact-or",
            "reviewed_at": "2026-03-15T12:00:00Z",
            "findings": []
        },
        "incident_created_at": "2026-03-13T14:00:00Z",
        "ingested_at": "2026-03-15T13:00:00Z"
    }
]

with open('real_world/intake.jsonl', 'w', encoding='utf-8') as f:
    for inc in incidents:
        f.write(json.dumps(inc, ensure_ascii=False) + '\n')

print('Created real_world/intake.jsonl with', len(incidents), 'incidents')