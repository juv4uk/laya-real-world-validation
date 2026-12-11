from laya import Router
import torch

router = Router(device="cuda", max_loaded=1, vega=False)

domain_question = {
    "type": "choice",
    "instructions": "Визнач конкретну підсистему, яка є джерелом несправності.",
    "criteria": {
        "build_toolchain": "Компілятор, парсер, лінкер, система збирання. Помилка вихідного коду або побудови виконуваного файла.",
        "application_logic": "Внутрішня логіка програми, алгоритми, обчислення, обробка файлів під час роботи.",
        "user_interface": "GUI, графічне вікно, форма, кнопка, віджет, подія OnClick, обробник введення або перемальовування.",
        "network": "DNS, TCP/IP, мережеве підключення, маршрутизація, HTTP та обмін даними.",
        "operating_system": "Операційна система, служби, драйвери, USB та виявлення фізичних пристроїв."
    }
}

failure_question = {
    "type": "choice",
    "instructions": "Визнач конкретний механізм або момент виникнення несправності.",
    "criteria": {
        "build_failure": "Помилка парсингу, компіляції або компонування. Виконуваного файла ще немає.",
        "initialization_failure": "Виконуваний файл існує, процес запускається, але не проходить початкову ініціалізацію.",
        "runtime_failure": "Програма вже працює, але її внутрішній код завершується помилкою або винятком.",
        "event_handling_failure": "Користувач натискає кнопку або вводить дані, але GUI-подія чи обробник не спрацьовує.",
        "rendering_failure": "Внутрішні дані змінюються правильно, але графічне вікно або елементи не оновлюються.",
        "connectivity_failure": "Не працює мережеве з'єднання, DNS або передача даних.",
        "device_detection_failure": "Операційна система не виявляє фізичний пристрій або не може завантажити його драйвер."
    }
}

cases = [
    ("build_toolchain", "build_failure",
     "Компілятор повідомляє Identifier not found і зупиняє компіляцію. Файл EXE не створено. Програму ще жодного разу не запускали."),

    ("build_toolchain", "build_failure",
     "Парсер знаходить синтаксичну помилку у вихідному коді. Збирання переривається до створення виконуваного файла."),

    ("application_logic", "runtime_failure",
     "Програма вже запущена та обробляє дані. Під час виконання функції обчислення виникає division by zero, процес аварійно завершується."),

    ("application_logic", "runtime_failure",
     "Програма нормально працює декілька хвилин. Під час читання файлу виникає Access violation у внутрішній функції, процес завершується."),

    ("user_interface", "event_handling_failure",
     "У формі Lazarus кнопка Save видима. Користувач натискає її, але GUI Click event та обробник OnClick не викликаються. Решта програми працює."),

    ("user_interface", "rendering_failure",
     "Обробка даних і всі обчислення завершуються правильно. Але Lazarus Form не перемальовує вікно після зміни стану елементів. Проблема у Paint та Repaint."),

    ("network", "connectivity_failure",
     "Комп'ютер підключений до мережі, але DNS resolution не працює і серверне доменне ім'я не перетворюється на IP-адресу."),

    ("operating_system", "device_detection_failure",
     "Windows не виявляє USB-накопичувач. У Device Manager відображається помилка завантаження драйвера пристрою.")
]

domain_correct = 0
failure_correct = 0

print("=== LAYA: INDEPENDENT GPU CLASSIFICATION ===")

for index, (expected_domain, expected_failure, state) in enumerate(cases, 1):

    domain_result = router.predict(
        state, {"domain": domain_question}
    )["answers"]["domain"]

    failure_result = router.predict(
        state, {"failure": failure_question}
    )["answers"]["failure"]

    domain = domain_result["choice"]
    failure = failure_result["choice"]

    domain_ok = domain == expected_domain
    failure_ok = failure == expected_failure

    domain_correct += int(domain_ok)
    failure_correct += int(failure_ok)

    print(f"\nТест {index}: {state}")

    print("\nDOMAIN")
    print("Очікувалось:", expected_domain)
    print("Отримано:", domain)
    print("Результат:", "PASS" if domain_ok else "MISMATCH")
    print("Answer confidence:", domain_result.get("answer_confidence"))
    print("Probabilities:", domain_result.get("probabilities"))

    print("\nFAILURE MODE")
    print("Очікувалось:", expected_failure)
    print("Отримано:", failure)
    print("Результат:", "PASS" if failure_ok else "MISMATCH")
    print("Answer confidence:", failure_result.get("answer_confidence"))
    print("Probabilities:", failure_result.get("probabilities"))

    print("-" * 55)

torch.cuda.synchronize()

print("\n=== FINAL RESULTS ===")
print("Domain:", domain_correct, "/", len(cases))
print("Failure mode:", failure_correct, "/", len(cases))
print("Total:", domain_correct + failure_correct, "/", len(cases) * 2)
print("GPU:", torch.cuda.get_device_name(0))
print("VRAM allocated:", round(torch.cuda.memory_allocated() / 1024**2), "MiB")
