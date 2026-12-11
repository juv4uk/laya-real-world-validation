from laya import Router
import torch

router = Router(device="cuda", max_loaded=1, vega=False)

questions = {
    "ui": {
        "type": "choice",
        "instructions": (
            "Визнач, чи є безпосереднім джерелом описаної несправності "
            "графічний інтерфейс користувача. "
            "Орієнтуйся на фактичний симптом, а не на те, "
            "що в тексті просто згадується програма або вікно."
        ),
        "criteria": {
            "user_interface": (
                "Так. Безпосередня проблема у GUI: форма, кнопка, "
                "віджет, Click event, OnClick, Paint, Repaint, "
                "введення користувача або відображення."
            ),
            "outside_interface": (
                "Ні. Джерело проблеми поза GUI: компілятор, "
                "синтаксис, алгоритм, внутрішня логіка програми, "
                "мережа, DNS, операційна система або драйвер."
            )
        }
    }
}

cases = [
    ("outside_interface",
     "Компілятор повідомляє Identifier not found і зупиняє компіляцію. Файл EXE не створено."),

    ("outside_interface",
     "Парсер знаходить синтаксичну помилку у вихідному коді. Збирання переривається до створення виконуваного файла."),

    ("outside_interface",
     "Програма вже запущена. Під час виконання функції обчислення виникає division by zero."),

    ("outside_interface",
     "Під час читання файлу виникає Access violation у внутрішній функції програми."),

    ("user_interface",
     "У формі Lazarus кнопка Save видима. Користувач натискає її, але GUI Click event та обробник OnClick не викликаються. Решта програми працює."),

    ("user_interface",
     "Обробка даних і всі обчислення завершуються правильно. Але Lazarus Form не перемальовує вікно після зміни стану елементів. Проблема у Paint та Repaint."),

    ("outside_interface",
     "Комп'ютер підключений до мережі, але DNS resolution не працює і доменне ім'я не перетворюється на IP-адресу."),

    ("outside_interface",
     "Windows не виявляє USB-накопичувач. У Device Manager відображається помилка завантаження драйвера.")
]

correct = 0

print("=== LAYA: GUI GATE TEST ===")

for i, (expected, state) in enumerate(cases, 1):
    result = router.predict(state, questions)
    answer = result["answers"]["ui"]

    predicted = answer["choice"]
    passed = predicted == expected
    correct += int(passed)

    probabilities = answer.get("probabilities", {})

    print(f"\nТест {i}: {'PASS' if passed else 'MISMATCH'}")
    print("Очікувалось:", expected)
    print("Отримано:", predicted)
    print("Answer confidence:", answer.get("answer_confidence"))
    print("Probabilities:", probabilities)

torch.cuda.synchronize()

print("\n=== ПІДСУМОК ===")
print("Правильних:", correct, "/", len(cases))
print("GPU:", torch.cuda.get_device_name(0))
print("VRAM:", round(torch.cuda.memory_allocated() / 1024**2), "MiB")
