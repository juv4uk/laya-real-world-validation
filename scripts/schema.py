"""Canonical question schema and label taxonomy shared by data prep, training and evaluation.

The two questions are independent classification tasks:

  domain  -> which subsystem is the direct source of the problem (6 labels)
  failure -> which mechanism produced the failure (8 labels)

The option keys are the answer keys. Descriptions are deliberately short and
mutually exclusive; the model renders each option as "<key>: <description>".
"""
from __future__ import annotations

DOMAIN_LABELS = [
    "build_toolchain",
    "application_logic",
    "user_interface",
    "network",
    "operating_system",
    "unknown_or_multiple",
]

FAILURE_LABELS = [
    "build_failure",
    "initialization_failure",
    "runtime_failure",
    "event_handling_failure",
    "rendering_failure",
    "connectivity_failure",
    "device_detection_failure",
    "unknown_or_multiple",
]

DOMAIN_QUESTION = {
    "type": "choice",
    "instructions": (
        "Визнач підсистему, яка є безпосереднім джерелом описаної технічної проблеми. "
        "Обери рівно одну категорію за фактичним симптомом, а не за згаданим словом."
    ),
    "criteria": {
        "build_toolchain": (
            "Компілятор, парсер, лінкер або система збирання: помилка вихідного коду "
            "чи побудови, виконуваний файл не створено."
        ),
        "application_logic": (
            "Внутрішня логіка програми: алгоритми, обчислення, обробка даних, "
            "виняток або аварія всередині робочого коду."
        ),
        "user_interface": (
            "GUI, форма, кнопка, віджет, обробник події, Paint, Repaint "
            "або відображення елементів."
        ),
        "network": (
            "Мережа, DNS, TCP/IP, підключення, маршрутизація або передавання даних."
        ),
        "operating_system": (
            "Операційна система, системні служби, драйвери, USB "
            "та виявлення фізичних пристроїв."
        ),
        "unknown_or_multiple": (
            "Опису недостатньо для визначення або проблема походить "
            "із кількох нероздільних підсистем."
        ),
    },
}

FAILURE_QUESTION = {
    "type": "choice",
    "instructions": (
        "Визнач механізм виникнення несправності. "
        "Обери рівно одну категорію за моментом і способом відмови."
    ),
    "criteria": {
        "build_failure": (
            "Помилка парсингу, компіляції або компонування; "
            "виконуваний файл ще не створено."
        ),
        "initialization_failure": (
            "Файл існує, процес стартує, але початкова ініціалізація не завершується: "
            "конфігурація, залежності, служба, стартовий виняток."
        ),
        "runtime_failure": (
            "Програма вже працює, але внутрішній код завершується винятком, "
            "аварією або помилкою обчислення."
        ),
        "event_handling_failure": (
            "Користувач діє з GUI, але подія або обробник (OnClick тощо) "
            "не спрацьовує чи дає хибний стан."
        ),
        "rendering_failure": (
            "Дані змінюються правильно, але вікно, форма або елементи "
            "не перемальовуються чи відображаються неправильно."
        ),
        "connectivity_failure": (
            "Не встановлюється або обривається мережеве з'єднання, "
            "не працює DNS чи передавання даних."
        ),
        "device_detection_failure": (
            "ОС не виявляє фізичний пристрій або не може завантажити його драйвер."
        ),
        "unknown_or_multiple": (
            "Опису недостатньо для визначення механізму або одночасно "
            "присутні кілька нероздільних механізмів."
        ),
    },
}

QUESTIONS = {"domain": DOMAIN_QUESTION, "failure": FAILURE_QUESTION}

LANG_GROUPS = ["uk", "uk-en", "en"]


def make_row(state: str, domain: str, failure: str, lang: str, family: str,
             provenance: str = "synthetic_authored") -> dict:
    """One JSONL training/eval record in the official {state, questions, expected} shape."""
    if domain not in DOMAIN_LABELS:
        raise ValueError("bad domain label %r" % (domain,))
    if failure not in FAILURE_LABELS:
        raise ValueError("bad failure label %r" % (failure,))
    if lang not in LANG_GROUPS:
        raise ValueError("bad language group %r" % (lang,))
    return {
        "state": state,
        "questions": QUESTIONS,
        "expected": {"domain": domain, "failure": failure},
        "meta": {
            "family": family,
            "lang": lang,
            "provenance": provenance,
        },
    }
