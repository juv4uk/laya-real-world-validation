import json
from laya import Router

router = Router(
    device="cuda",
    max_loaded=1,
    vega=False
)

state = """
Після оновлення програма перестала запускатися.
Потрібно дослідити помилку та визначити її причину.
"""

questions = {
    "category": {
        "type": "choice",
        "instructions": "Визнач категорію проблеми.",
        "criteria": {
            "compiler": "Помилка компіляції.",
            "runtime": "Помилка під час виконання.",
            "interface": "Проблема графічного інтерфейсу.",
            "other": "Інша проблема."
        }
    },
    "investigation": {
        "type": "noul",
        "instructions": "Чи потрібна додаткова технічна діагностика?"
    }
}

result = router.predict(state, questions)

print("\n=== РЕЗУЛЬТАТ LAYA ===")
print("Модель:", result["routing"]["model"])
print(json.dumps(result["answers"], ensure_ascii=False, indent=2))

