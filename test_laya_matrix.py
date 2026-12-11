from laya import Router

router = Router(device="cpu", max_loaded=1, vega=False)

questions = {
    "category": {
        "type": "choice",
        "instructions": "Визнач фактичну категорію описаної проблеми.",
        "criteria": {
            "compiler": "Помилка компіляції або синтаксису, програма не збирається.",
            "runtime": "Програма збирається, але помиляється або аварійно завершується під час виконання.",
            "interface": "Проблема графічного інтерфейсу, елементів керування або відображення.",
            "other": "Проблема операційної системи, мережі, обладнання або інша проблема."
        }
    }
}

cases = [
    ("compiler", "Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється."),
    ("compiler", "Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт."),
    ("runtime", "Проєкт успішно компілюється, але під час запуску завершується з помилкою division by zero."),
    ("runtime", "Програма збирається без помилок, але під час читання файлу аварійно завершується з Access violation."),
    ("interface", "Програма працює, але після натискання кнопки Зберегти нічого не відбувається."),
    ("interface", "Після відкриття головного вікна всі обчислення працюють, але графічні елементи не перемальовуються."),
    ("other", "Windows підключена до мережі, але DNS не може визначити IP-адресу сервера."),
    ("other", "Після підключення USB-накопичувача операційна система не бачить нового диска.")
]

print("\n=== LAYA: УКРАЇНСЬКА ТЕСТОВА МАТРИЦЯ ===")

correct = 0

for index, (expected, state) in enumerate(cases, 1):
    result = router.predict(state, questions)
    answer = result["answers"]["category"]

    predicted = answer["choice"]
    passed = predicted == expected
    correct += int(passed)

    print(f"\nТест {index}: {'PASS' if passed else 'MISMATCH'}")
    print("Очікувалось:", expected)
    print("Отримано:", predicted)
    print("Answer confidence:", answer.get("answer_confidence"))
    print("Confidence:", answer.get("confidence"))
    print("Probabilities:", answer.get("probabilities"))

print(f"\nПІДСУМОК: {correct}/{len(cases)}")
