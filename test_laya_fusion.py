from laya import Router
import torch

router = Router(device="cuda", max_loaded=1, vega=False)

ui_question = {
    "type": "choice",
    "instructions": "Визнач, чи є безпосереднім джерелом несправності графічний інтерфейс.",
    "criteria": {
        "user_interface": (
            "Проблема у GUI: форма, кнопка, Click event, "
            "OnClick, Paint, Repaint або відображення."
        ),
        "outside_interface": (
            "Проблема поза GUI: компіляція, внутрішня логіка, "
            "DNS, мережа, операційна система або драйвер."
        )
    }
}

failure_question = {
    "type": "choice",
    "instructions": "Визнач конкретний механізм несправності.",
    "criteria": {
        "build_failure": "Помилка компіляції або збирання.",
        "initialization_failure": "Помилка початкового запуску.",
        "runtime_failure": "Помилка внутрішнього коду під час виконання.",
        "event_handling_failure": "Не працює обробник GUI-події.",
        "rendering_failure": "Не оновлюється графічне відображення.",
        "connectivity_failure": "Не працює мережа або DNS.",
        "device_detection_failure": "Не виявляється фізичний пристрій або драйвер."
    }
}

cases = [
    ("outside_interface",
     "Компілятор повідомляє Identifier not found і зупиняє компіляцію. Файл EXE не створено. Програму ще не запускали."),

    ("outside_interface",
     "Парсер знаходить синтаксичну помилку у вихідному коді. Збирання переривається до створення виконуваного файла."),

    ("outside_interface",
     "Програма вже запущена. Під час виконання функції обчислення виникає division by zero."),

    ("outside_interface",
     "Під час читання файлу виникає Access violation у внутрішній функції програми."),

    ("user_interface",
     "У формі Lazarus кнопка Save видима. Користувач натискає її, але GUI Click event та обробник OnClick не викликаються."),

    ("user_interface",
     "Обчислення працюють правильно, але Lazarus Form не перемальовує вікно після зміни стану елементів. Проблема у Paint та Repaint."),

    ("outside_interface",
     "Комп'ютер підключений до мережі, але DNS resolution не працює і доменне ім'я не перетворюється на IP-адресу."),

    ("outside_interface",
     "Windows не виявляє USB-накопичувач. У Device Manager відображається помилка завантаження драйвера.")
]

print("=== LAYA: FUSION ROUTER ===")

for i, (expected, state) in enumerate(cases, 1):

    failure = router.predict(
        state, {"failure": failure_question}
    )["answers"]["failure"]

    ui = router.predict(
        state, {"ui": ui_question}
    )["answers"]["ui"]

    failure_choice = failure["choice"]
    failure_score = failure.get("answer_confidence", 0)

    ui_choice = ui["choice"]
    ui_score = ui.get("answer_confidence", 0)

    system_failures = {
        "connectivity_failure",
        "device_detection_failure"
    }

    if failure_choice in system_failures and failure_score >= 0.60:
        decision = "outside_interface"
        reason = "Підтверджено системний або мережевий механізм"

    elif ui_score >= 0.60:
        decision = ui_choice
        reason = "GUI-класифікатор пройшов поріг"

    else:
        decision = "needs_review"
        reason = "Недостатньо впевнений результат"

    print(f"\nТЕСТ {i}")
    print("Очікувалось:", expected)
    print("Failure:", failure_choice, failure_score)
    print("UI:", ui_choice, ui_score)
    print("FUSED:", decision)
    print("Причина:", reason)
    print("Результат:",
          "PASS" if decision == expected else
          "REVIEW" if decision == "needs_review" else "MISMATCH")

torch.cuda.synchronize()

print("\nGPU:", torch.cuda.get_device_name(0))
print("VRAM:", round(torch.cuda.memory_allocated() / 1024**2), "MiB")
