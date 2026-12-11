from laya import Router
import torch

router = Router(device="cuda", max_loaded=1, vega=False)

questions = {
    "domain": {
        "type": "choice",
        "instructions": "Визнач підсистему, у якій виникла проблема.",
        "criteria": {
            "build_toolchain": "Компілятор, парсер, лінкер або система збирання. Програма не створюється через помилки побудови.",
            "application": "Внутрішня логіка або процес самої програми під час запуску чи виконання.",
            "user_interface": "Графічний інтерфейс, кнопки, форми, введення, події користувача або перемальовування.",
            "network": "Мережа, DNS, підключення, маршрутизація або обмін даними.",
            "operating_system": "Операційна система, драйвери, системні служби або виявлення пристроїв."
        }
    },
    "stage": {
        "type": "choice",
        "instructions": "Визнач етап або характер виникнення проблеми.",
        "criteria": {
            "build": "Помилка виникає під час компіляції або збирання програми.",
            "startup": "Програма зібрана, але не може запуститися.",
            "execution": "Програма запустилася, але помиляється під час виконання.",
            "interaction": "Проблема виникає у відповідь на дію користувача або натискання елемента керування.",
            "rendering": "Проблема відображення, малювання або оновлення графічних елементів.",
            "connectivity": "Проблема мережевого з'єднання або визначення адрес.",
            "device_detection": "Операційна система не виявляє або не підключає пристрій."
        }
    }
}

cases = [
    ("build_toolchain", "build",
     "Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється."),

    ("build_toolchain", "build",
     "Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт."),

    ("application", "execution",
     "Проєкт успішно компілюється, але під час запуску завершується з помилкою division by zero."),

    ("application", "execution",
     "Програма збирається без помилок, але під час читання файлу аварійно завершується з Access violation."),

    ("user_interface", "interaction",
     "Кнопка Зберегти відображається нормально, але її обробник натискання не викликається. Решта програми працює."),

    ("user_interface", "rendering",
     "Обчислення програми працюють правильно, але графічні елементи вікна не перемальовуються після зміни даних."),

    ("network", "connectivity",
     "Windows підключена до мережі, але DNS не може визначити IP-адресу сервера."),

    ("operating_system", "device_detection",
     "Windows не виявляє USB-накопичувач, а диспетчер пристроїв повідомляє про помилку драйвера.")
]

domain_correct = 0
stage_correct = 0

print("=== LAYA: HIERARCHICAL GPU CLASSIFICATION ===")

for i, (expected_domain, expected_stage, state) in enumerate(cases, 1):
    result = router.predict(state, questions)
    answers = result["answers"]

    domain = answers["domain"]["choice"]
    stage = answers["stage"]["choice"]

    domain_ok = domain == expected_domain
    stage_ok = stage == expected_stage

    domain_correct += int(domain_ok)
    stage_correct += int(stage_ok)

    print(f"\nТест {i}")
    print("Домен:", domain, "| Очікувався:", expected_domain,
          "|", "PASS" if domain_ok else "MISMATCH")
    print("Етап:", stage, "| Очікувався:", expected_stage,
          "|", "PASS" if stage_ok else "MISMATCH")

    print("Domain confidence:",
          answers["domain"].get("answer_confidence"))
    print("Stage confidence:",
          answers["stage"].get("answer_confidence"))

torch.cuda.synchronize()

print("\n=== ПІДСУМОК ===")
print("Domain:", domain_correct, "/", len(cases))
print("Stage:", stage_correct, "/", len(cases))
print("Разом:", domain_correct + stage_correct, "/", len(cases) * 2)
print("CUDA:", torch.cuda.get_device_name(0))
print("VRAM allocated:",
      round(torch.cuda.memory_allocated() / 1024**2), "MiB")
