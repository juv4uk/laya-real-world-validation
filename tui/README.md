# Laya TUI — локальна консоль моделей

Перший інтерфейс Laya на Free Pascal для Windows Terminal / PowerShell та Linux terminal.

## Архітектура

TUI — тонкий клієнт. Він не імпортує Python, не копіює класифікаційну таксономію і не завантажує ваги самостійно.

- **Pascal TUI**: вибір профілю, load/unload, введення запиту, показ відповіді й імовірностей.
- **Python/Laya backend**: єдиний власник Router, моделей і пам'яті пристрою.
- **HTTP API**: тільки loopback 127.0.0.1, без авторизації, тому не можна відкривати порт у LAN або інтернет.
- **Схема питань**: повертається з канонічного scripts/schema.py через GET /schema; TUI не має власної копії taxonomy.

max_loaded=1 зберігається: одночасно резидентний лише один profile. Завантаження другого профілю замінює перший через той самий Python Router.

## Збірка

Потрібен Free Pascal із пакетами FCL, що містять fphttpclient і fpjson.

PowerShell:

    .\tui\build.ps1

або вручну:

    New-Item -ItemType Directory -Force .\tui\bin, .\tui\build | Out-Null
    fpc -FE.\tui\bin -FU.\tui\build -oLayaTui.exe .\tui\laya-tui.pas

Linux:

    sudo apt-get install fp-compiler fp-units-fcl fp-units-net
    mkdir -p tui/bin tui/build
    fpc -FEtui/bin -FUtui/build -oLayaTui tui/laya-tui.pas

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
| ↑ / ↓ | вибір профілю |
| Enter | завантажити вибраний профіль |
| P | запит до завантаженої моделі |
| U | вивантажити вибраний профіль |
| R | оновити стан backend |
| H | довідка |
| Q | вихід |

## Межі першого зрізу

- Підтримано один рядок запиту; багаторядковий редактор і історія розмов ще не реалізовані.
- TUI показує сирі класифікаційні відповіді Laya (domain, failure) та probability map.
- Калібрування, abstention gate, real-world split і locked test не запускаються з TUI.
- Прогноз не є підтвердженим діагнозом і не змінює datasets або ваги.
- Реальні інциденти та приватні split-файли не читаються цим інтерфейсом.

## Ліцензія

Власний код і документація цього зрізу підпадають під кореневу ліцензію ВОЛЬНІСТЬ. Laya, PyTorch і модельні ваги зберігають власні upstream-умови.
