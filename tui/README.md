# Laya TUI — локальна консоль моделей

Локальний текстовий інтерфейс Laya на Free Pascal, побудований на **Free Vision Unicode** — Turbo Vision-сумісному TUI-фреймворку, який використовує і текстова IDE Free Pascal.

## Архітектура

TUI — тонкий клієнт. Він не імпортує Python, не копіює класифікаційну таксономію і не завантажує ваги самостійно.

- **Free Vision TUI**: TApplication, меню, статусна лінія, вікно профілів, list box, кнопки та діалог введення.
- **Python/Laya backend**: єдиний власник Router, моделей і пам'яті пристрою.
- **HTTP API**: тільки loopback 127.0.0.1, без авторизації, тому порт не можна відкривати в LAN або інтернет.
- **Схема питань**: повертається з канонічного scripts/schema.py через GET /schema; TUI не має власної копії taxonomy.

Використовуються Unicode-модулі Free Vision: UDrivers, UViews, UMenus, UDialogs, UApp, UMsgBox. Це важливо для українських написів. Орієнтир API — офіційний приклад FPC packages/fv/examples/testuapp.pas.

max_loaded=1 зберігається: одночасно резидентний лише один profile. Завантаження другого профілю замінює перший через той самий Python Router.

## Збірка у Windows

Потрібен Free Pascal із Free Vision package. Якщо пакет уже встановлений разом із компілятором, достатньо:

    .\tui\build.ps1

Для збірки без попередньо встановлених FV units скрипт також перевіряє стандартний шлях fpcupdeluxe:

    C:\fpcupdeluxe\fpcsrc\packages\fv\src

Якщо він існує, вихідні .pas та .inc Free Vision додаються до пошуку компілятора. Це використовує джерела FPC, а не копіює їх у репозиторій.

## Збірка у Linux

Потрібні FPC, FCL/HTTP/JSON units і пакет Free Vision:

    sudo apt-get install fp-compiler fp-units-fcl fp-units-net fp-units-fv
    mkdir -p tui/bin tui/build
    fpc -B -FEtui/bin -FUtui/build -otui-laya tui/laya-tui.pas

## Запуск

В одному вікні PowerShell із кореня репозиторію запусти backend. Для CPU-середовища:

    python .\real_world\serving\serve_profiles.py --device cpu --host 127.0.0.1 --port 8765

Для CUDA-середовища, де PyTorch бачить GPU:

    python .\real_world\serving\serve_profiles.py --device cuda --host 127.0.0.1 --port 8765

В іншому вікні:

    .\tui\run.ps1

Або напряму:

    .\tui\bin\LayaTui.exe

За потреби можна вказати інший локальний API URL:

    .\tui\bin\LayaTui.exe --url http://127.0.0.1:8765

Backend має використовувати те саме Python-середовище, у якому встановлені Laya 0.6.0, PyTorch та залежності цього репозиторію. Сам TUI не встановлює Python, CUDA або модельні ваги.

## Клавіші

| Клавіша | Дія |
|---|---|
| F2 | оновити стан backend |
| F3 | поставити запит |
| F5 | завантажити вибраний профіль |
| F6 | вивантажити вибраний профіль |
| Alt+X | вихід |

Такі самі дії доступні через меню та кнопки у вікні.

## Межі першого зрізу

- Діалог запиту поки приймає один рядок; багаторядковий редактор і історія розмов ще не реалізовані.
- TUI показує класифікаційні відповіді Laya (domain, failure), confidence та три найімовірніші класи.
- Калібрування, abstention gate, real-world split і locked test не запускаються з TUI.
- Прогноз не є підтвердженим діагнозом і не змінює datasets або ваги.
- Реальні інциденти та приватні split-файли не читаються цим інтерфейсом.
- HTTP-виклики синхронні: поки модель завантажується або відповідає, UI не обробляє інші події. Асинхронне виконання буде окремим етапом.

## Ліцензія

Власний код і документація цього зрізу підпадають під кореневу ліцензію ВОЛЬНІСТЬ. Free Vision, Laya, PyTorch і модельні ваги зберігають власні upstream-умови; Free Vision надається окремим пакетом FPC.
