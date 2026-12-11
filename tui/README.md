# Vyshnia Terminal — локальна консоль Laya

**Vyshnia Terminal** — назва й інтерфейсний бренд цієї консолі; Laya залишається рушієм моделей і backend. У верхньому лівому куті меню-бару стоїть пункт `o-o Vyshnia` — аналог системного меню Apple у macOS. У ньому розміщено «Про Vyshnia Terminal» та вихід; далі йдуть меню «Модель» і «Запит». Знак `o-o` навмисно ASCII-only, щоб він стабільно відображався в Windows Terminal.

Для українського Unicode TUI потрібен FPC **3.3.1 або новіший trunk**, який містить Unicode-модулі Free Vision (UDrivers, UViews, UMenus, UDialogs, UApp). Старий пакет Free Vision із FPC 3.2.2 містить класичні модулі без Unicode-префікса; з ним ця програма не збирається.

## Архітектура

TUI — тонкий клієнт. Він не імпортує Python, не копіює класифікаційну таксономію і не завантажує ваги самостійно.

- **Free Vision TUI**: TApplication, меню, статусна лінія, список профілів, окремий вибір моделі, видимий останній запит, прокручувана панель відповіді та кнопка копіювання.
- **Python/Laya backend**: єдиний власник Router, моделей і пам'яті пристрою.
- **HTTP API**: тільки loopback 127.0.0.1, без авторизації, тому порт не можна відкривати в LAN або інтернет.
- **Схема питань**: повертається з канонічного scripts/schema.py через GET /schema; TUI не має власної копії taxonomy.

Використовуються Unicode-модулі Free Vision: UDrivers, UViews, UMenus, UDialogs, UApp. Результати й помилки відображаються в основній панелі, без модальних вікон повідомлень. Це важливо для українських написів. Орієнтир API — офіційний приклад FPC packages/fv/examples/testuapp.pas.

max_loaded=1 зберігається: одночасно резидентний лише один profile. Завантаження другого профілю замінює перший через той самий Python Router.

## Збірка у Windows

Потрібен Free Pascal 3.3.1 із Free Vision Unicode. У твоєму fpcupdeluxe вихідні коди лежать у:

    C:\fpcupdeluxe\fpcsrc\packages\fv\src

Збірка:

    .\tui\build.ps1

За замовчуванням скрипт використовує компілятор:

    C:\fpcupdeluxe\fpc\bin\x86_64-win64\fpc.exe

Це той самий шлях FPCUPdeluxe, який відповідає стандартній структурі Windows-інсталяції. Якщо компілятор встановлений інакше, передай точний шлях:

    .\tui\build.ps1 -FpcCompiler "D:\FPC\bin\x86_64-win64\fpc.exe"

Скрипт автоматично додає шлях до вихідного Free Vision, якщо він знайдений. Якщо потрібен інший шлях:

    .\tui\build.ps1 -FpcSourceRoot D:\fpcupdeluxe\fpcsrc

Переважний варіант — використовувати встановлені Free Vision units відповідної версії FPC; вихідні коди є резервним механізмом компілятора.

## Збірка у Linux

CI встановлює офіційний FPC 3.3.1 snapshot і збирає з його Unicode Free Vision units. Для локального встановлення потрібен еквівалентний FPC trunk snapshot:

    fpc -iV
    fpc -B -FEtui/bin -FUtui/build -otui-laya tui/laya-tui.pas

Не підмінюй Unicode Free Vision модулями Drivers/Views/Menus/Dialogs/App з FPC 3.2.2.

## Запуск

В одному вікні PowerShell із кореня репозиторію запусти backend. Для CPU-середовища:

    python .\real_world\serving\serve_profiles.py --device cpu --host 127.0.0.1 --port 8765

Для CUDA-середовища, де PyTorch бачить GPU:

    python .\real_world\serving\serve_profiles.py --device cuda --host 127.0.0.1 --port 8765

В іншому вікні:

    .\tui\run.ps1

На Windows скрипт автоматично встановлює кодову сторінку 65001 та UTF-8 для вводу/виводу PowerShell перед запуском Unicode TUI. Ручний \`chcp 65001\` для стандартного сценарію не потрібен.

Або напряму:

    .\tui\bin\LayaTui.exe

За потреби можна вказати інший локальний API URL:

    .\tui\bin\LayaTui.exe --url http://127.0.0.1:8765

Backend має використовувати те саме Python-середовище, у якому встановлені Laya 0.6.0, PyTorch та залежності цього репозиторію. Під час старту `serve_profiles.py` автоматично завантажує профіль `laya-uk-tech-v1` із локальної папки `artifacts/laya-multilingual-uk-tech-v1`; TUI відразу бачить його як завантажений. Профіль `multilingual` залишається ручним fallback через F4 → вибір → F5. У GPU одночасно тримається лише одна модель. Якщо файлів checkpoint бракує або завантаження не вдалося, причина з'являється у статусі TUI та в `GET /health`. Сам TUI не встановлює Python, CUDA або модельні ваги.

## Клавіші

| Клавіша | Дія |
|---|---|
| F2 | оновити стан backend |
| F3 | поставити запит до активної моделі |
| F4 | відкрити список і вибрати модель |
| F5 | завантажити вибрану модель |
| F6 | вивантажити вибрану модель |
| F7 | скопіювати повну відповідь у буфер обміну Windows |
| F8 | прокручуваний сирий JSON останнього прогнозу |
| F9 | прокручуваний огляд повної схеми GET /schema |
| F11 | прокручуваний повний стан GET /health і діагностика |
| Alt+X | вихід |

Послідовність роботи: **F4 → вибрати модель → F5 → F3**. Після прогнозу текст запиту залишається у верхній панелі, повна відповідь — у прокручуваній нижній панелі. Окремі прокручувані інспектори доступні через F8 (raw JSON), F9 (schema), F11 (health і діагностика). **F7** або кнопка «Копіювати» поміщає повну відповідь (разом із переносами рядків) у буфер обміну Windows. Вивантаження профілю доступне через F6 і меню.

## Межі першого зрізу

- Діалог запиту поки приймає один рядок; багаторядковий редактор і історія розмов ще не реалізовані. На екрані зберігається останній надісланий запит.
- TUI показує класифікаційні відповіді Laya (domain, failure), confidence та три найімовірніші класи.
- Калібрування, abstention gate, real-world split і locked test не запускаються з TUI.
- Прогноз не є підтвердженим діагнозом і не змінює datasets або ваги.
- Реальні інциденти та приватні split-файли не читаються цим інтерфейсом.
- HTTP-виклики синхронні: поки модель завантажується або відповідає, UI не обробляє інші події. Асинхронне виконання буде окремим етапом.

## Ліцензія

Власний код і документація цього зрізу підпадають під кореневу ліцензію ВОЛЬНІСТЬ. Free Vision, Laya, PyTorch і модельні ваги зберігають власні upstream-умови; Free Vision надається окремим пакетом FPC.


## Що показує TUI і звідки береться кожне поле

Джерело істини — бекенд. TUI нічого не вигадує і не дублює підписів.

| Поле API | Де в TUI | Файл |
|---|---|---|
| `GET /health` → `device` | панель стану, рядок «Пристрій» | `tui/status.pas` |
| `max_loaded` + `loaded` | «У пам'яті: N / M» | `tui/status.pas` |
| `default_profile` | «Типовий» | `tui/status.pas` |
| `auto_load_default` | «Автозавантаж.» | `tui/status.pas` |
| `registered` | «Зареєстровано: N» | `tui/status.pas` |
| `auto_task_detection` | «Автовизнач. задачі» | `tui/status.pas` |
| `load_error` | «Помилка» — **окремий рядок, видно завжди** | `tui/status.pas` |
| `profiles` | список профілів (віджет) | `tui/laya-tui.pas` |
| | `profile_details` → `source`, `role`, `description`, `enabled` | F11: всі конфігуровані профілі, включно з вимкненими | `tui/status.pas` |
| `GET /schema` → `questions`, `type`, `instructions`, `criteria` | F9: обидва завдання, усі мітки й описи; останні domain/failure choices окремо позначені | `tui/schema_view.pas` |
| `POST /predict` → `answers` | результат | `tui/laya-tui.pas` |
| час і розмір відповіді | рядок «Час / Розмір» | `tui/laya-tui.pas` |
| сирий JSON | F8 і меню Vyshnia → «Сирий JSON прогнозу»; список прокручується | `tui/laya-tui.pas` |
| повний стан і діагностика | F11; список прокручується, а `load_error` залишається першим рядком головної панелі | `tui/laya-tui.pas` |
| `server_version` | блок «Діагностика» | `tui/status.pas` |
| `requests_total` / `requests_failed` | «Запитів: N (збоїв: M)» | `tui/status.pas` |
| `last_response_ms` | «Остання відповідь» | `tui/status.pas` |
| `config_path` | «Конфігурація» | `tui/status.pas` |

### Чому `load_error` — окремий рядок

Раніше причина збою потрапляла лише в рядок стану, де її затирала наступна
подія. Тепер вона виводиться першою, з маркером `!!!`, і після невдалого
F5 TUI повторно читає `GET /health`. Повний текст і решта полів доступні
у прокручуваному вікні F11.

### Повні профільні метадані

`/health.profile_details` будується з усіх записів `profiles.yaml`, у тому
числі з `enabled: false`. Поле `profiles` зберігає стару семантику Router
і містить лише доступні для завантаження профілі. Якщо YAML не має одного з
метаданих `source`, `role`, `description`, `enabled`, API не вигадує його:
відсутній ключ залишається відсутнім, а TUI показує `NOT_VERIFIED`.

### Структура `/schema` — перевірено за джерелом

`scripts/schema.py` віддає:

```json
{"questions": {
  "domain":  {"type": "choice", "instructions": "...", "criteria": {...}},
  "failure": {"type": "choice", "instructions": "...", "criteria": {...}}
}}
```

**Мітки — це ключі об'єкта `criteria`**, а значення — описи. Полів
`labels`, `options` чи `choices` у схемі немає. `tui/check_contract.py`
падає, якщо `schema_view.pas` почне їх читати.

Кількість: `domain` — 6, `failure` — 8. Контракт звіряє це з
`DOMAIN_LABELS` і `FAILURE_LABELS` у `scripts/schema.py`.

### Відкат на ASCII

Один прапорець вимикає **всі** не-ASCII гліфи — і знак Vyshnia, і тире
в панелях:

```bash
LayaTui --ascii
set LAYATUI_ASCII=1
```

`status.AsciiOnly` і `schema_view.AsciiOnly` виставляються в
`ParseArguments`. Відкат повний, не частковий.

### Чому підписи міток не в Pascal

`domain` (6 міток) і `failure` (8 міток) живуть у `scripts/schema.py`.
Копія в Pascal розійшлася б із джерелом при першій же зміні. Модуль
`schema_view.pas` лише читає `/schema`; `tui/check_contract.py` перевіряє,
що жодна назва або опис мітки не скопійовані в будь-який `.pas`-файл.

### Діагностика

Лічильники `requests_total` і `requests_failed` збільшуються в єдиній
точці відповіді (`_send`), тому не залежать від маршруту. Вони **не
впливають на inference** — це лише лічильники.

`last_response_ms` — час останнього прогнозу, виміряний **у TUI** навколо
`HttpPost`, а не взятий із бекенда: так видно те, що відчуває користувач.

### Нові файли

| Файл | Призначення |
|---|---|
| `tui/status.pas` | панель стану з `/health` — лише рядки, без Free Vision |
| `tui/schema_view.pas` | огляд `/schema` — лише рядки, без Free Vision |
| `scripts/test_health_details.py` | тести розширеного `/health` |

Обидва модулі навмисно не залежать від віконного шару: їх можна
перевірити окремо, і вони не тягнуть нових залежностей.


Після успішного `POST /predict` TUI повторно читає `/health`: серверні лічильники та `last_response_ms` у повному перегляді стану відображають уже завершений прогноз. Окремий рядок результату вимірює повний клієнтський час HTTP POST.
