import torch
from laya import Router

router = Router(device="cuda", max_loaded=1, vega=False)

questions = {
    "category": {
        "type": "choice",
        "instructions": "Визнач фактичну категорію описаної проблеми.",
        "criteria": {
            "compiler": "Помилка компіляції або синтаксису, програма не збирається.",
            "runtime": "Програма збирається, але помиляється під час виконання.",
            "interface": "Проблема графічного інтерфейсу або його елементів.",
            "other": "Проблема операційної системи, мережі, обладнання або інша."
        }
    }
}

cases = [
    ("compiler", "Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється."),
    ("compiler", "Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт."),
    ("runtime", "Проєкт успішно компілюється, але під час запуску завершується з помилкою division by zero."),
    ("runtime", "Програма збирається без помилок, але під час читання файлу аварійно завершується з Access violation."),
    ("interface", "Програма працює, але після натискання кнопки Зберегти нічого не відбувається."),
    ("interface", "Усі обчислення працюють, але графічні елементи вікна не перемальовуються."),
    ("other", "Windows підключена до мережі, але DNS не може визначити IP-адресу сервера."),
    ("other", "Після підключення USB-накопичувача операційна система не бачить нового диска.")
]

correct = 0
print("=== LAYA GPU VERIFIED MATRIX ===")

for index, (expected, state) in enumerate(cases, 1):
    result = router.predict(state, questions)
    model_name = result["routing"]["model"]

    agent = router._agents.get(model_name)
    if agent is None:
        raise RuntimeError(f"Не знайдено завантажену модель: {model_name}")

    parameter_device = next(agent.model.parameters()).device
    actual_device = agent.device

    if actual_device.type != "cuda" or parameter_device.type != "cuda":
        raise RuntimeError(
            f"GPU fallback: agent={actual_device}, parameters={parameter_device}"
        )

    answer = result["answers"]["category"]
    predicted = answer["choice"]
    passed = predicted == expected
    correct += int(passed)

    print(f"\nТест {index}: {'PASS' if passed else 'MISMATCH'}")
    print("Очікувалось:", expected)
    print("Отримано:", predicted)
    print("Модель:", model_name)
    print("Agent device:", actual_device)
    print("Parameter device:", parameter_device)
    print("Answer confidence:", answer.get("answer_confidence"))

print("\n=== GPU MEMORY ===")
print("Allocated:", round(torch.cuda.memory_allocated() / 1024**2), "MiB")
print("Peak allocated:", round(torch.cuda.max_memory_allocated() / 1024**2), "MiB")
print("Reserved:", round(torch.cuda.memory_reserved() / 1024**2), "MiB")

print(f"\nПІДСУМОК: {correct}/{len(cases)}")
print("GPU inference: CONFIRMED")
