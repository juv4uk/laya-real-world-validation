"""Build the UK/EN technical-diagnostics dataset for Laya `multilingual`.

Layout
------
The dataset is a list of scenario *families*. A family is one concrete symptom
(for example "linker cannot resolve a symbol") with a fixed pair of labels
``(domain, failure)`` and one or two paraphrases in each language group:

    uk      pure Ukrainian
    uk-en   Ukrainian with English technical terms (build error, OnClick, DNS ...)
    en      English

A whole family is assigned to exactly one split, so no paraphrase or topic of a
test family is ever seen during training. Label coverage is asserted for every
split: each of the six ``domain`` and each of the eight ``failure`` labels must
appear in train, validation and test.

Outputs (under ``data/``)
    train.jsonl, validation.jsonl, test.jsonl
    legacy_regression.jsonl   the original test_laya_*.py cases, kept separate
    dataset_stats.json        counts and coverage, for the report

The legacy set is NOT the independent test for the fine-tune: it uses the older
question schemas from the hand-written scripts and exists only to detect
regressions on behaviour we already had.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from schema import (  # noqa: E402
    DOMAIN_LABELS,
    FAILURE_LABELS,
    QUESTIONS,
    make_row,
)

LANG_KEYS = [("uk", "uk"), ("uk-en", "uk_en"), ("en", "en")]

# ---------------------------------------------------------------------------
# Scenario families. `split` is the whole-family assignment.
# ---------------------------------------------------------------------------
FAMILIES = [
    # ------------------------------ train ------------------------------
    dict(id="build_identifier_typo", domain="build_toolchain", failure="build_failure", split="train",
         uk=[
             "Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється.",
             "Компілятор Lazarus зупиняється на рядку з невідомим ідентифікатором і не створює EXE. Програму ще не запускали.",
         ],
         uk_en=[
             "Компілятор видає build error E2003 Identifier not found. EXE file не створюється.",
             "Під час build виникає compile error: невідомий identifier. Виконуваний файл відсутній.",
         ],
         en=[
             "The compiler reports E2003 Identifier not found and stops. No executable file is produced.",
             "A compile error on an unknown identifier prevents the build from producing an EXE.",
         ]),
    dict(id="build_syntax", domain="build_toolchain", failure="build_failure", split="train",
         uk=[
             "Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт.",
             "У вихідному коді пропущено крапку з комою, парсер зупиняє збирання до створення виконуваного файла.",
         ],
         uk_en=[
             "Після edit коду з'являється syntax error, компіляція не завершується.",
             "Compiler падає на missing semicolon; executable не створено.",
         ],
         en=[
             "After a code change the compiler reports a syntax error and refuses to build the project.",
             "A missing semicolon makes the parser abort the build before any executable is produced.",
         ]),
    dict(id="build_linker_symbol", domain="build_toolchain", failure="build_failure", split="train",
         uk=[
             "Компонування переривається: лінкер не знаходить зовнішній символ, виконуваний файл не створюється.",
             "FPC повідомляє undefined symbol на етапі link; збирання завершується помилкою.",
         ],
         uk_en=[
             "Linker error: unresolved external symbol, EXE не створюється.",
             "На етапі linking отримуємо undefined reference, build failed.",
         ],
         en=[
             "Linking fails with an unresolved external symbol, so no executable is created.",
             "The linker reports undefined reference during the link step and the build stops.",
         ]),
    dict(id="app_init_config", domain="application_logic", failure="initialization_failure", split="train",
         uk=[
             "Програма запускається, але під час читання конфігураційного файлу виникає виняток, і старт переривається.",
             "EXE існує, процес починається, але ініціалізація зупиняється через відсутній файл налаштувань.",
         ],
         uk_en=[
             "At startup програма читає config file, отримує exception і не проходить initialization.",
             "Process стартує, але init падає: config не знайдено.",
         ],
         en=[
             "The program starts but throws while reading its config file, so startup does not complete.",
             "The executable runs, yet initialization aborts because the settings file is missing.",
         ]),
    dict(id="app_init_missing_dll", domain="application_logic", failure="initialization_failure", split="train",
         uk=[
             "Під час запуску програма не знаходить потрібну бібліотеку DLL і завершується до відкриття головного вікна.",
             "Процес стартує, але ініціалізація переривається, бо залежна бібліотека відсутня в каталозі.",
         ],
         uk_en=[
             "Startup failed: missing DLL dependency, головне вікно не відкривається.",
             "At initialization система не знаходить library, процес завершується.",
         ],
         en=[
             "At startup a required DLL is missing and the process exits before the main window opens.",
             "Initialization aborts because a dependent library cannot be loaded.",
         ]),
    dict(id="rt_division_zero", domain="application_logic", failure="runtime_failure", split="train",
         uk=[
             "Програма вже працює і обробляє дані; під час обчислення виникає division by zero, процес аварійно завершується.",
             "Під час виконання функції розрахунку дільник дорівнює нулю, і програма падає з помилкою.",
         ],
         uk_en=[
             "Під час runtime обчислення ділить на нуль, виникає exception, процес завершується.",
             "Division by zero у робочому коді під час execution; програма аварійно закривається.",
         ],
         en=[
             "While the program is running and processing data, a division by zero aborts the process.",
             "At runtime the calculation divides by zero and the application crashes with an exception.",
         ]),
    dict(id="rt_access_violation", domain="application_logic", failure="runtime_failure", split="train",
         uk=[
             "Програма працює кілька хвилин, але під час читання файлу виникає Access violation у внутрішній функції.",
             "Під час обробки даних процес звертається до недійсної адреси пам'яті й аварійно завершується.",
         ],
         uk_en=[
             "Runtime Access violation під час читання file у внутрішній логіці, процес падає.",
             "Під час execution виникає memory access error у робочому коді, програма закривається.",
         ],
         en=[
             "After running for a while, an Access violation occurs inside an internal function while reading a file.",
             "During data processing the process touches an invalid memory address and crashes.",
         ]),
    dict(id="rt_nil_pointer", domain="application_logic", failure="runtime_failure", split="train",
         uk=[
             "Під час виконання програма звертається до nil-об'єкта і завершується з помилкою.",
             "У робочому коді не перевірено покажчик; під час виклику методу виникає аварія.",
         ],
         uk_en=[
             "Runtime nil pointer dereference у внутрішній логіці, процес падає.",
             "Execution падає, бо object = nil і код звертається до його методу.",
         ],
         en=[
             "At runtime the code dereferences a nil object and the program terminates with an error.",
             "An unchecked pointer causes a crash during a method call inside the working code.",
         ]),
    dict(id="rt_index_range", domain="application_logic", failure="runtime_failure", split="train",
         uk=[
             "Під час обробки масиву індекс виходить за межі, і програма завершується з помилкою.",
             "У циклі обробки списку виникає range check error; процес аварійно зупиняється.",
         ],
         uk_en=[
             "Runtime index out of range під час обробки array, програма падає.",
             "Execution завершується range check error у внутрішньому циклі.",
         ],
         en=[
             "While iterating an array an index goes out of range and the program aborts.",
             "A range check error in the list-processing loop terminates the process.",
         ]),
    dict(id="ui_click_no_handler", domain="user_interface", failure="event_handling_failure", split="train",
         uk=[
             "Кнопка Save у формі Lazarus видима, але натискання не викликає обробник OnClick; решта програми працює.",
             "Користувач натискає кнопку, але GUI Click event не спрацьовує і дія не виконується.",
         ],
         uk_en=[
             "У формі кнопка Save не реагує: Click event та OnClick handler не викликаються.",
             "Button натискається, але event не firing, handler не запускається.",
         ],
         en=[
             "The Save button is visible, but clicking it never fires the OnClick handler; the rest of the program works.",
             "The user presses the button, the GUI click event does not fire, and no action is performed.",
         ]),
    dict(id="ui_checkbox_state", domain="user_interface", failure="event_handling_failure", split="train",
         uk=[
             "Прапорець у формі не змінює свій стан після кліку, хоча подія мала б його оновити.",
             "Вибір у списку не фіксується: обробник події користувача не змінює значення елемента.",
         ],
         uk_en=[
             "Checkbox не оновлює state після click; GUI event не передає нове значення.",
             "Клік по item у ListBox не викликає handler, вибір не зберігається.",
         ],
         en=[
             "A checkbox does not change state after a click even though the event should update it.",
             "Selecting an item in the list is not registered because the event handler never updates the value.",
         ]),
    dict(id="ui_repaint", domain="user_interface", failure="rendering_failure", split="train",
         uk=[
             "Обчислення завершуються правильно, але форма не перемальовує вікно після зміни стану елементів; проблема у Paint та Repaint.",
             "Дані оновлюються, проте графічні елементи вікна залишаються старими, доки не перетягнути вікно.",
         ],
         uk_en=[
             "Calculations працюють, але Form не repaint після зміни даних; Paint не викликається.",
             "Дані змінюються, але UI не refresh; елементи показують старий стан.",
         ],
         en=[
             "Calculations finish correctly, but the form does not repaint after its element state changes; Paint and Repaint are involved.",
             "The data is updated, yet the window's graphical elements stay stale until the window is dragged.",
         ]),
    dict(id="ui_flicker", domain="user_interface", failure="rendering_failure", split="train",
         uk=[
             "Під час оновлення форми вікно сильно блимає і частина елементів зникає на час перемальовування.",
             "Графічне відображення смикається: панель перемальовується кілька разів і показує артефакти.",
         ],
         uk_en=[
             "Form flicker під час update: панель перемальовується і показує artifacts.",
             "Rendering нестабільний, elements зникають на час Repaint.",
         ],
         en=[
             "While the form refreshes, the window flickers badly and some controls vanish during the repaint.",
             "The rendering stutters as the panel redraws several times and shows visual artifacts.",
         ]),
    dict(id="ui_form_create", domain="user_interface", failure="initialization_failure", split="train",
         uk=[
             "Головна форма не створюється під час старту: ініціалізація вікна завершується помилкою ресурсу.",
             "Програма стартує, але GUI не ініціалізується, і головне вікно не відкривається через помилку форми.",
         ],
         uk_en=[
             "At startup main form creation failed: resource error під час initialization GUI.",
             "Process стартує, але Form не створюється, вікно не відкривається.",
         ],
         en=[
             "The main form cannot be created at startup because initializing the window hits a resource error.",
             "The process starts, but the GUI fails to initialize and the main window never opens.",
         ]),
    dict(id="net_dns", domain="network", failure="connectivity_failure", split="train",
         uk=[
             "Комп'ютер підключений до мережі, але DNS не перетворює ім'я сервера на IP-адресу.",
             "Підключення є, проте запит до DNS-сервера не повертає адресу, і з'єднання не встановлюється.",
         ],
         uk_en=[
             "Network є, але DNS resolution не працює: hostname не перетворюється на IP.",
             "DNS lookup fails під час connect, сервер недоступний за іменем.",
         ],
         en=[
             "The computer is connected to the network, but DNS does not resolve the server hostname to an IP address.",
             "The link is up, yet the DNS query returns no address and the connection cannot be established.",
         ]),
    dict(id="net_tcp_timeout", domain="network", failure="connectivity_failure", split="train",
         uk=[
             "TCP-з'єднання з сервером не встановлюється: спроби завершуються тайм-аутом.",
             "Клієнт надсилає запит, але відповіді немає, і з'єднання обривається за тайм-аутом.",
         ],
         uk_en=[
             "TCP connect timeout: connection до server не встановлюється.",
             "Request надсилається, але response немає, socket закривається за timeout.",
         ],
         en=[
             "The TCP connection to the server never opens; every attempt ends in a timeout.",
             "The client sends a request, receives no response, and the socket closes on timeout.",
         ]),
    dict(id="net_tls_handshake", domain="network", failure="connectivity_failure", split="train",
         uk=[
             "З'єднання з сервером обривається на етапі TLS-рукостискання, сертифікат не приймається.",
             "HTTPS-запит не проходить: рукостискання TLS завершується помилкою, дані не передаються.",
         ],
         uk_en=[
             "TLS handshake failed: HTTPS connection обривається, certificate rejected.",
             "Під час secure connection виникає SSL error, обмін даними не відбувається.",
         ],
         en=[
             "The connection drops during the TLS handshake because the certificate is rejected.",
             "An HTTPS request fails at the TLS handshake with an SSL error, so no data is exchanged.",
         ]),
    dict(id="os_usb", domain="operating_system", failure="device_detection_failure", split="train",
         uk=[
             "Windows не виявляє USB-накопичувач; у диспетчері пристроїв видно помилку драйвера.",
             "Після підключення флешки операційна система не бачить нового диска.",
         ],
         uk_en=[
             "Windows не detected USB drive; Device Manager показує driver error.",
             "Після plug-in ОС не бачить removable device, диск не з'являється.",
         ],
         en=[
             "Windows does not detect the USB drive; Device Manager shows a driver error.",
             "After the flash drive is plugged in, the operating system does not see a new disk.",
         ]),
    dict(id="os_driver_load", domain="operating_system", failure="device_detection_failure", split="train",
         uk=[
             "Драйвер пристрою не завантажується, тому операційна система показує пристрій як невідомий.",
             "Після підключення обладнання ОС не може встановити драйвер і пристрій не працює.",
         ],
         uk_en=[
             "Driver load failed: ОС показує unknown device, пристрій не працює.",
             "Після connect ОС не встановлює driver, hardware недоступний.",
         ],
         en=[
             "The device driver fails to load, so the operating system shows the hardware as an unknown device.",
             "After the hardware is attached the OS cannot install its driver and the device does not work.",
         ]),
    dict(id="unknown_vague_train", domain="unknown_or_multiple", failure="unknown_or_multiple", split="train",
         uk=[
             "Після оновлення щось зламалося, але подробиць немає: невідомо, де саме виникає проблема.",
             "Користувач каже, що програма поводиться неправильно, але не уточнює ні помилку, ні етап.",
         ],
         uk_en=[
             "Після update щось не працює, але details відсутні, джерело невідоме.",
             "Report без подробиць: error не вказано, stage невідомий.",
         ],
         en=[
             "Something broke after the update, but no details are given and the source is unknown.",
             "The user says the program behaves incorrectly but gives neither the error nor the stage.",
         ]),
    dict(id="unknown_multiple_train", domain="unknown_or_multiple", failure="unknown_or_multiple", split="train",
         uk=[
             "Одночасно не працює і збирання, і мережа, і інтерфейс; описати одну причину неможливо.",
             "У звіті змішано кілька незалежних збоїв, і жоден із них не можна виділити як основну причину.",
         ],
         uk_en=[
             "Кілька проблем одночасно: build, network та UI, єдину cause визначити не можна.",
             "Report містить кілька independent failures, основну cause не виділити.",
         ],
         en=[
             "Building, networking and the interface are all broken at once; a single cause cannot be identified.",
             "The report mixes several independent failures and none can be singled out as the main cause.",
         ]),

    # ---------------------------- validation ----------------------------
    dict(id="build_unit_path", domain="build_toolchain", failure="build_failure", split="validation",
         uk=["FPC не знаходить unit за вказаним шляхом, тому компіляція зупиняється до створення EXE."],
         uk_en=["FPC unit not found: compiler не знаходить module, build зупиняється."],
         en=["FPC cannot find a unit on the configured search path, so compilation stops before an EXE exists."]),
    dict(id="app_init_db", domain="application_logic", failure="initialization_failure", split="validation",
         uk=["Програма стартує, але початкове підключення до бази даних не вдається, і ініціалізація переривається."],
         uk_en=["At startup DB connection failed, initialization не завершується."],
         en=["The program starts but its initial database connection fails, so initialization aborts."]),
    dict(id="rt_file_not_found", domain="application_logic", failure="runtime_failure", split="validation",
         uk=["Під час роботи програма намагається відкрити відсутній файл і завершується з винятком."],
         uk_en=["Runtime file not found exception у робочому коді, процес падає."],
         en=["While running, the program tries to open a missing file and terminates with an exception."]),
    dict(id="rt_json_parse", domain="application_logic", failure="runtime_failure", split="validation",
         uk=["Під час обробки даних JSON виявляється пошкодженим, парсер кидає виняток і програма падає."],
         uk_en=["Runtime JSON parse error під час обробки response, process завершується."],
         en=["During data processing the JSON turns out to be malformed, the parser throws, and the program crashes."]),
    dict(id="ui_keydown", domain="user_interface", failure="event_handling_failure", split="validation",
         uk=["Клавіатурний обробник у формі не спрацьовує: натискання клавіш не викликає подію."],
         uk_en=["KeyDown handler не firing: клавіатурна подія у GUI не обробляється."],
         en=["The keyboard handler in the form does not fire; key presses produce no event."]),
    dict(id="ui_layout_clip", domain="user_interface", failure="rendering_failure", split="validation",
         uk=["Елементи форми відображаються обрізаними й накладаються після зміни розміру вікна."],
         uk_en=["Layout broken: controls обрізаються та overlapping після resize, rendering неправильний."],
         en=["Form controls are clipped and overlap after the window is resized; the layout renders incorrectly."]),
    dict(id="net_route", domain="network", failure="connectivity_failure", split="validation",
         uk=["Маршрут до сервера відсутній: пакети не доходять, з'єднання не встановлюється."],
         uk_en=["No route to host: network packets не доходять до server, connect failed."],
         en=["There is no route to the server, packets never arrive, and the connection cannot be established."]),
    dict(id="os_com_port", domain="operating_system", failure="device_detection_failure", split="validation",
         uk=["COM-порт не з'являється в системі після підключення адаптера; пристрій не визначається."],
         uk_en=["COM port не detected після підключення adapter, device не з'являється."],
         en=["The COM port does not appear after the adapter is connected; the device is not detected."]),
    dict(id="unknown_vague_val", domain="unknown_or_multiple", failure="unknown_or_multiple", split="validation",
         uk=["На форумі пишуть, що після інсталяції нічого не працює, але не вказують ні повідомлення, ні етап."],
         uk_en=["User повідомляє, що app не працює після install, але error та stage не вказані."],
         en=["A user reports the app stopped working after installation but gives neither an error nor a stage."]),
    dict(id="unknown_multiple_val", domain="unknown_or_multiple", failure="unknown_or_multiple", split="validation",
         uk=["Заявка перелічує збій збирання, відмову мережі та завислий інтерфейс одночасно, без деталей."],
         uk_en=["Ticket lists build failure, network refusal та UI hang одночасно, без details."],
         en=["A ticket lists a build failure, a network refusal and a hung interface at the same time, with no details."]),

    # ------------------------------- test -------------------------------
    dict(id="build_incompatible_types", domain="build_toolchain", failure="build_failure", split="test",
         uk=["Компілятор повідомляє про несумісність типів і не створює виконуваний файл."],
         uk_en=["Compile error: incompatible types, EXE не створюється."],
         en=["The compiler reports incompatible types and no executable is produced."]),
    dict(id="build_missing_unit", domain="build_toolchain", failure="build_failure", split="test",
         uk=["У проєкті відсутній потрібний модуль, і збирання зупиняється з помилкою до створення EXE."],
         uk_en=["Missing unit у uses: build зупиняється, executable не створено."],
         en=["A required module is missing from the project, so the build stops with an error before any EXE exists."]),
    dict(id="app_init_missing_config", domain="application_logic", failure="initialization_failure", split="test",
         uk=["Виконуваний файл є, але під час старту не знайдено файл конфігурації, і ініціалізація не завершується."],
         uk_en=["At startup config file missing: initialization aborts, процес не доходить до main window."],
         en=["The executable exists, but startup cannot find the config file and initialization does not complete."]),
    dict(id="rt_nil_deref", domain="application_logic", failure="runtime_failure", split="test",
         uk=["Під час роботи програма звертається до неіснуючого об'єкта й аварійно завершується."],
         uk_en=["Runtime nil object access у внутрішньому коді, process crash."],
         en=["At runtime the program accesses a non-existent object and crashes."]),
    dict(id="rt_overflow", domain="application_logic", failure="runtime_failure", split="test",
         uk=["Під час обчислення виникає переповнення цілого числа, і програма завершується з помилкою."],
         uk_en=["Integer overflow під час runtime calculation, exception завершує процес."],
         en=["An integer overflow during a calculation makes the program terminate with an error."]),
    dict(id="ui_menu_item", domain="user_interface", failure="event_handling_failure", split="test",
         uk=["Пункт меню у формі не реагує на вибір: подія меню не викликає обробник."],
         uk_en=["Menu item click не firing: handler не викликається у GUI."],
         en=["A menu item does not respond to selection; the menu event never calls its handler."]),
    dict(id="ui_scale_refresh", domain="user_interface", failure="rendering_failure", split="test",
         uk=["Після зміни масштабу графічні елементи не перемальовуються і показують старий вміст."],
         uk_en=["After scale change UI не refresh, elements показують stale content."],
         en=["After the display scale changes, the widgets do not repaint and keep showing stale content."]),
    dict(id="net_proxy", domain="network", failure="connectivity_failure", split="test",
         uk=["Запит не проходить через проксі: з'єднання з сервером не встановлюється."],
         uk_en=["Proxy connection failed: request не доходить до server, connect не встановлюється."],
         en=["The request cannot get through the proxy, so the connection to the server is never established."]),
    dict(id="net_tcp_reset", domain="network", failure="connectivity_failure", split="test",
         uk=["Під час обміну даними сервер скидає TCP-з'єднання, і передача обривається."],
         uk_en=["TCP connection reset by peer під час data exchange, передача обривається."],
         en=["During the exchange the server resets the TCP connection and the transfer is aborted."]),
    dict(id="os_printer", domain="operating_system", failure="device_detection_failure", split="test",
         uk=["Операційна система не виявляє принтер після підключення; драйвер пристрою не завантажується."],
         uk_en=["OS не detected printer: driver не завантажується після підключення."],
         en=["The operating system does not detect the printer after it is connected; the device driver fails to load."]),
    dict(id="os_service", domain="operating_system", failure="device_detection_failure", split="test",
         uk=["Системна служба не запускається, і підключене обладнання залишається невидимим для ОС."],
         uk_en=["System service не стартує, тому device не detected операційною системою."],
         en=["A system service does not start, so the attached hardware stays invisible to the OS."]),
    dict(id="unknown_multiple_test", domain="unknown_or_multiple", failure="unknown_or_multiple", split="test",
         uk=["У звіті згадано і помилку компіляції, і збій мережі, і зависання вікна без подробиць; одну причину виділити не можна."],
         uk_en=["Report mentions build error, network failure та UI hang без details; single cause неможливо."],
         en=["The report mentions a build error, a network failure and a frozen window with no details; a single cause cannot be isolated."]),
]


# ---------------------------------------------------------------------------
# Legacy regression set: the original test_laya_*.py cases, original schemas.
# ---------------------------------------------------------------------------
CATEGORY4 = {
    "category": {
        "type": "choice",
        "instructions": "Визнач фактичну категорію описаної проблеми.",
        "criteria": {
            "compiler": "Помилка компіляції або синтаксису, програма не збирається.",
            "runtime": "Програма збирається, але помиляється або аварійно завершується під час виконання.",
            "interface": "Проблема графічного інтерфейсу, елементів керування або відображення.",
            "other": "Проблема операційної системи, мережі, обладнання або інша проблема.",
        },
    }
}

UI2 = {
    "ui": {
        "type": "choice",
        "instructions": (
            "Визнач, чи є безпосереднім джерелом описаної несправності "
            "графічний інтерфейс користувача. Орієнтуйся на фактичний симптом, "
            "а не на те, що в тексті просто згадується програма або вікно."
        ),
        "criteria": {
            "user_interface": (
                "Так. Безпосередня проблема у GUI: форма, кнопка, віджет, Click event, "
                "OnClick, Paint, Repaint, введення користувача або відображення."
            ),
            "outside_interface": (
                "Ні. Джерело проблеми поза GUI: компілятор, синтаксис, алгоритм, "
                "внутрішня логіка програми, мережа, DNS, операційна система або драйвер."
            ),
        },
    }
}

DOMAIN5 = {
    "domain": {
        "type": "choice",
        "instructions": "Визнач конкретну підсистему, яка є джерелом несправності.",
        "criteria": {
            "build_toolchain": "Компілятор, парсер, лінкер, система збирання. Помилка вихідного коду або побудови виконуваного файла.",
            "application_logic": "Внутрішня логіка програми, алгоритми, обчислення, обробка файлів під час роботи.",
            "user_interface": "GUI, графічне вікно, форма, кнопка, віджет, подія OnClick, обробник введення або перемальовування.",
            "network": "DNS, TCP/IP, мережеве підключення, маршрутизація, HTTP та обмін даними.",
            "operating_system": "Операційна система, служби, драйвери, USB та виявлення фізичних пристроїв.",
        },
    }
}

FAILURE7 = {
    "failure": {
        "type": "choice",
        "instructions": "Визнач конкретний механізм або момент виникнення несправності.",
        "criteria": {
            "build_failure": "Помилка парсингу, компіляції або компонування. Виконуваного файла ще немає.",
            "initialization_failure": "Виконуваний файл існує, процес запускається, але не проходить початкову ініціалізацію.",
            "runtime_failure": "Програма вже працює, але її внутрішній код завершується помилкою або винятком.",
            "event_handling_failure": "Користувач натискає кнопку або вводить дані, але GUI-подія чи обробник не спрацьовує.",
            "rendering_failure": "Внутрішні дані змінюються правильно, але графічне вікно або елементи не оновлюються.",
            "connectivity_failure": "Не працює мережеве з'єднання, DNS або передача даних.",
            "device_detection_failure": "Операційна система не виявляє фізичний пристрій або не може завантажити його драйвер.",
        },
    }
}

STAGE7 = {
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
            "device_detection": "Операційна система не виявляє або не підключає пристрій.",
        },
    }
}

# (source_file, questions, [(state, {qid: label}), ...])
LEGACY = [
    ("test_laya_independent.py", {**DOMAIN5, **FAILURE7}, [
        ("Компілятор повідомляє Identifier not found і зупиняє компіляцію. Файл EXE не створено. Програму ще жодного разу не запускали.", {"domain": "build_toolchain", "failure": "build_failure"}),
        ("Парсер знаходить синтаксичну помилку у вихідному коді. Збирання переривається до створення виконуваного файла.", {"domain": "build_toolchain", "failure": "build_failure"}),
        ("Програма вже запущена та обробляє дані. Під час виконання функції обчислення виникає division by zero, процес аварійно завершується.", {"domain": "application_logic", "failure": "runtime_failure"}),
        ("Програма нормально працює декілька хвилин. Під час читання файлу виникає Access violation у внутрішній функції, процес завершується.", {"domain": "application_logic", "failure": "runtime_failure"}),
        ("У формі Lazarus кнопка Save видима. Користувач натискає її, але GUI Click event та обробник OnClick не викликаються. Решта програми працює.", {"domain": "user_interface", "failure": "event_handling_failure"}),
        ("Обробка даних і всі обчислення завершуються правильно. Але Lazarus Form не перемальовує вікно після зміни стану елементів. Проблема у Paint та Repaint.", {"domain": "user_interface", "failure": "rendering_failure"}),
        ("Комп'ютер підключений до мережі, але DNS resolution не працює і серверне доменне ім'я не перетворюється на IP-адресу.", {"domain": "network", "failure": "connectivity_failure"}),
        ("Windows не виявляє USB-накопичувач. У Device Manager відображається помилка завантаження драйвера пристрою.", {"domain": "operating_system", "failure": "device_detection_failure"}),
    ]),
    ("test_laya_fusion.py", {**UI2, **FAILURE7}, [
        ("Компілятор повідомляє Identifier not found і зупиняє компіляцію. Файл EXE не створено. Програму ще не запускали.", {"ui": "outside_interface"}),
        ("Парсер знаходить синтаксичну помилку у вихідному коді. Збирання переривається до створення виконуваного файла.", {"ui": "outside_interface"}),
        ("Програма вже запущена. Під час виконання функції обчислення виникає division by zero.", {"ui": "outside_interface"}),
        ("Під час читання файлу виникає Access violation у внутрішній функції програми.", {"ui": "outside_interface"}),
        ("У формі Lazarus кнопка Save видима. Користувач натискає її, але GUI Click event та обробник OnClick не викликаються.", {"ui": "user_interface"}),
        ("Обчислення працюють правильно, але Lazarus Form не перемальовує вікно після зміни стану елементів. Проблема у Paint та Repaint.", {"ui": "user_interface"}),
        ("Комп'ютер підключений до мережі, але DNS resolution не працює і доменне ім'я не перетворюється на IP-адресу.", {"ui": "outside_interface"}),
        ("Windows не виявляє USB-накопичувач. У Device Manager відображається помилка завантаження драйвера.", {"ui": "outside_interface"}),
    ]),
    ("test_laya_ui_gate.py", UI2, [
        ("Компілятор повідомляє Identifier not found і зупиняє компіляцію. Файл EXE не створено.", {"ui": "outside_interface"}),
        ("Парсер знаходить синтаксичну помилку у вихідному коді. Збирання переривається до створення виконуваного файла.", {"ui": "outside_interface"}),
        ("Програма вже запущена. Під час виконання функції обчислення виникає division by zero.", {"ui": "outside_interface"}),
        ("Під час читання файлу виникає Access violation у внутрішній функції програми.", {"ui": "outside_interface"}),
        ("У формі Lazarus кнопка Save видима. Користувач натискає її, але GUI Click event та обробник OnClick не викликаються. Решта програми працює.", {"ui": "user_interface"}),
        ("Обробка даних і всі обчислення завершуються правильно. Але Lazarus Form не перемальовує вікно після зміни стану елементів. Проблема у Paint та Repaint.", {"ui": "user_interface"}),
        ("Комп'ютер підключений до мережі, але DNS resolution не працює і доменне ім'я не перетворюється на IP-адресу.", {"ui": "outside_interface"}),
        ("Windows не виявляє USB-накопичувач. У Device Manager відображається помилка завантаження драйвера.", {"ui": "outside_interface"}),
    ]),
    ("test_laya_hierarchical.py", {**DOMAIN5, **STAGE7}, [
        ("Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється.", {"domain": "build_toolchain", "stage": "build"}),
        ("Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт.", {"domain": "build_toolchain", "stage": "build"}),
        ("Проєкт успішно компілюється, але під час запуску завершується з помилкою division by zero.", {"domain": "application_logic", "stage": "execution"}),
        ("Програма збирається без помилок, але під час читання файлу аварійно завершується з Access violation.", {"domain": "application_logic", "stage": "execution"}),
        ("Кнопка Зберегти відображається нормально, але її обробник натискання не викликається. Решта програми працює.", {"domain": "user_interface", "stage": "interaction"}),
        ("Обчислення програми працюють правильно, але графічні елементи вікна не перемальовуються після зміни даних.", {"domain": "user_interface", "stage": "rendering"}),
        ("Windows підключена до мережі, але DNS не може визначити IP-адресу сервера.", {"domain": "network", "stage": "connectivity"}),
        ("Windows не виявляє USB-накопичувач, а диспетчер пристроїв повідомляє про помилку драйвера.", {"domain": "operating_system", "stage": "device_detection"}),
    ]),
    ("test_laya_matrix.py", CATEGORY4, [
        ("Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється.", {"category": "compiler"}),
        ("Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт.", {"category": "compiler"}),
        ("Проєкт успішно компілюється, але під час запуску завершується з помилкою division by zero.", {"category": "runtime"}),
        ("Програма збирається без помилок, але під час читання файлу аварійно завершується з Access violation.", {"category": "runtime"}),
        ("Програма працює, але після натискання кнопки Зберегти нічого не відбувається.", {"category": "interface"}),
        ("Після відкриття головного вікна всі обчислення працюють, але графічні елементи не перемальовуються.", {"category": "interface"}),
        ("Windows підключена до мережі, але DNS не може визначити IP-адресу сервера.", {"category": "other"}),
        ("Після підключення USB-накопичувача операційна система не бачить нового диска.", {"category": "other"}),
    ]),
    ("test_laya_matrix_gpu_verified.py", CATEGORY4, [
        ("Під час компіляції виникає помилка E2003: Identifier not found. Виконуваний файл не створюється.", {"category": "compiler"}),
        ("Після зміни коду компілятор повідомляє про синтаксичну помилку й відмовляється збирати проєкт.", {"category": "compiler"}),
        ("Проєкт успішно компілюється, але під час запуску завершується з помилкою division by zero.", {"category": "runtime"}),
        ("Програма збирається без помилок, але під час читання файлу аварійно завершується з Access violation.", {"category": "runtime"}),
        ("Програма працює, але після натискання кнопки Зберегти нічого не відбувається.", {"category": "interface"}),
        ("Усі обчислення працюють, але графічні елементи вікна не перемальовуються.", {"category": "interface"}),
        ("Windows підключена до мережі, але DNS не може визначити IP-адресу сервера.", {"category": "other"}),
        ("Після підключення USB-накопичувача операційна система не бачить нового диска.", {"category": "other"}),
    ]),
]


def _write_jsonl(path: str, rows: list) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _coverage(rows: list) -> dict:
    dom = {k: 0 for k in DOMAIN_LABELS}
    fail = {k: 0 for k in FAILURE_LABELS}
    langs = {}
    for r in rows:
        dom[r["expected"]["domain"]] += 1
        fail[r["expected"]["failure"]] += 1
        langs[r["meta"]["lang"]] = langs.get(r["meta"]["lang"], 0) + 1
    return {"domain": dom, "failure": fail, "langs": langs}


def build(out_dir: str) -> dict:
    splits = {"train": [], "validation": [], "test": []}
    for fam in FAMILIES:
        if fam["split"] not in splits:
            raise ValueError("bad split %r" % (fam["split"],))
        for lang, key in LANG_KEYS:
            texts = fam.get(key) or []
            if not texts:
                raise ValueError("family %r has no %s text" % (fam["id"], lang))
            for text in texts:
                splits[fam["split"]].append(
                    make_row(text.strip(), fam["domain"], fam["failure"], lang, fam["id"])
                )

    # Integrity: no state text shared across splits, no duplicate (state) inside a split.
    seen = {}
    for split, rows in splits.items():
        local = set()
        for r in rows:
            if r["state"] in local:
                raise ValueError("duplicate state inside %s: %r" % (split, r["state"][:60]))
            local.add(r["state"])
            if r["state"] in seen:
                raise ValueError("state leaks across %s and %s: %r"
                                 % (seen[r["state"]], split, r["state"][:60]))
            seen[r["state"]] = split

    # Coverage: every label in every split.
    cov = {}
    for split, rows in splits.items():
        c = _coverage(rows)
        cov[split] = c
        missing_dom = [k for k, v in c["domain"].items() if v == 0]
        missing_fail = [k for k, v in c["failure"].items() if v == 0]
        if missing_dom or missing_fail:
            raise ValueError("%s missing labels: domain=%r failure=%r"
                             % (split, missing_dom, missing_fail))
        if set(c["langs"]) != {"uk", "uk-en", "en"}:
            raise ValueError("%s missing a language group: %r" % (split, c["langs"]))

    # Legacy rows.
    legacy = []
    for source, questions, cases in LEGACY:
        for state, expected in cases:
            legacy.append({
                "state": state,
                "questions": questions,
                "expected": expected,
                "meta": {"source": source, "lang": "uk", "provenance": "legacy_test_script"},
            })

    _write_jsonl(os.path.join(out_dir, "train.jsonl"), splits["train"])
    _write_jsonl(os.path.join(out_dir, "validation.jsonl"), splits["validation"])
    _write_jsonl(os.path.join(out_dir, "test.jsonl"), splits["test"])
    _write_jsonl(os.path.join(out_dir, "legacy_regression.jsonl"), legacy)

    stats = {
        "families_total": len(FAMILIES),
        "family_splits": {s: sorted({r["meta"]["family"] for r in rows}) for s, rows in splits.items()},
        "rows": {s: len(r) for s, r in splits.items()},
        "items": {s: len(r) * 2 for s, r in splits.items()},
        "coverage": cov,
        "legacy_rows": len(legacy),
        "legacy_sources": sorted({r["meta"]["source"] for r in legacy}),
        "questions": QUESTIONS,
    }
    with open(os.path.join(out_dir, "dataset_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=os.path.join("data"))
    args = ap.parse_args()
    stats = build(args.out)
    print(json.dumps({k: stats[k] for k in
                      ("families_total", "rows", "items", "legacy_rows", "legacy_sources")},
                     ensure_ascii=False, indent=2))
    for split, c in stats["coverage"].items():
        print("\n[%s] langs=%r" % (split, c["langs"]))
        print("  domain :", c["domain"])
        print("  failure:", c["failure"])


if __name__ == "__main__":
    main()
