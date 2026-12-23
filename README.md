<!-- vyshnia-logo -->
<h5 align="center"><samp>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;,-.&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;,'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;.--'.-'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;.&nbsp;&nbsp;\&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;'&nbsp;.&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;\&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;`---'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;.-~~~~~~~~~~~~~~~~~~~~~-.<br>
&nbsp;(&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;)<br>
&nbsp;`-.__.-~~-.__.-~~-.__.--'<br>
&nbsp;|&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;|<br>
&nbsp;|=======================|<br>
&nbsp;|&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;|<br>
&nbsp;|_______________________|
</samp></h5>

# Laya 0.6.0 — перевірка технічної діагностики на реальних інцидентах

**Автор · Author:** [AHAPXICT](https://github.com/juv4uk)

Цей репозиторій містить два окремі результати:

1. Дослідницький head-only fine-tuning мультимовної Laya для українських та англомовних технічних інцидентів: папка artifacts/laya-multilingual-uk-tech-v1 (seed 42) і контроль seed 43. Звіт: TRAINING_REPORT.md.
2. Локальний каркас **Real-World Validation** для збору, розмітки, розділення, калібрування та чесного оцінювання реальних інцидентів без перенавчання або зміни ваг. План: REAL_WORLD_VALIDATION_PLAN.md.

Оригінальна модель `multilingual` залишається окремим загальним профілем для ручного вибору. Локальний serving/TUI за замовчуванням автоматично завантажує `laya-uk-tech-v1` для технічних інцидентів (задачі `domain` та `failure`); `multilingual` не завантажується під час старту. Одночасно резидентна лише одна модель (`max_loaded=1`), а перемикання профілю вивантажує попередню.

> **Поточний стан:** реальних інцидентів ще немає. Split-файли не зберігаються в Git: `rw_split.py` створить `real_world/train.jsonl`, `validation.jsonl`, `calibration.jsonl` і `locked_test.jsonl` локально після появи adjudicated real incidents. Ці шляхи ігноруються Git, щоб не публікувати приватні журнали. Усі fixture-перевірки тестують інфраструктуру, а не якість моделі.

## Мови документації

Цей файл — основний README українською. Англійська копія: README.en.md.

## Ліцензія та походження

**Авторство.** Авторська робота в цьому репозиторії є виключно роботою AHAPXICT. Автор не дозволяє применшувати його внесок у розвиток наук і технологій або приписувати його роботу машині чи іншій людині.

**Authorship.** The authored work in this repository is solely the work of AHAPXICT. The author does not permit belittling this contribution to science and technology, or attributing the work to a machine or to another person.

Наш підтверджений оригінальний авторський внесок — під **ВОЛЬНОСТЯМИ** ([LICENSE](LICENSE)): авторський каркас Real-World Validation, документація, схеми, інструкції, власні fixture та конфігурації в межах підтверджених прав. Кореневий LICENSE не змінює права на сторонні матеріали.

Код Laya та upstream multilingual checkpoint зберігають Apache-2.0; encoder jhu-clsp/mmBERT-base — MIT; інші компоненти, залежності, моделі, ваги, токенізатори й дані — власні upstream-умови та attribution. Див. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) і копії ліцензій у LICENSES/. Fine-tuned checkpoints не стають автоматично авторським матеріалом під кореневими ВОЛЬНОСТЯМИ. Реальні incident records залишаються локальними/конфіденційними й не публікуються через наявність цього LICENSE.

Переваги ВОЛЬНОСТЕЙ за задумом: вільне користування, вивчення, зміна й творення нового; взаємність волі; рівність автора й користувача; недопущення влади над наступником; прагнення залишати більше можливостей і менше залежності; короткий людський текст. Усе сказано в самому LICENSE.

Не називай ВОЛЬНОСТІ MIT/GPL/Apache, copyleft, public domain, OSI-approved або стандартним SPDX ID. Не домислюй patent grant, warranties, liability, termination, sublicensing, source disclosure, share-alike чи галузеві заборони. Не застосовуй нератифіковані VEPL/HFL-чернетки. Не змінюй LICENSE без прямого рішення власника.

Повна нормативна політика й агентський алгоритм: [Політика ліцензування «ВОЛЬНОСТІ»](https://github.com/juv4uk/pravda/blob/master/docs/LICENSING-POLICY.md).

## Середовище

Використовуй тільки локальне середовище проєкту. Не змінюй системний Python, глобальний CUDA або site-packages.

    .\.venv-cu126\Scripts\python.exe --version
    .\.venv-cu126\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"

Очікувана конфігурація робочої машини: Python 3.12, Laya 0.6.0, PyTorch 2.14.1+cu126, CUDA 12.6 та GTX 1050 Ti. Скрипти інфраструктурного self-test не потребують GPU або checkpoint.

## 1. Fixture self-test

Перевіряє схему, redaction, сімейне розбиття, manifest, agreement, calibration, окремі abstention-пороги, cost, paired comparison та gates на штучних fixture-даних.

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_selftest.py

Очікуваний фінал:

    SELFTEST PASS: all tools wired; results are fixture-only, not model quality.

Self-test не записує дані до реальних split-файлів. Самі `train.jsonl`, `validation.jsonl`, `calibration.jsonl` і `locked_test.jsonl` створюються локально після появи реальних інцидентів та ігноруються Git, щоб випадково не опублікувати приватні журнали чи персональні дані.

## 2. Збір і розмітка інцидентів

Спочатку прочитай real_world/ANNOTATION_GUIDE.md та JSON Schema real_world/schema/incident.schema.json.

Для кожного реального інциденту зберігай:
- стабільні incident_id та family_id;
- систему-джерело й конкретну версію;
- мову uk, uk-en або en;
- опис state та redacted evidence;
- дві незалежні анотації;
- явну adjudication з письмовим обґрунтуванням.

Не копіюй у датасет токени, паролі, email, домашні шляхи чи інші приватні дані. Не завантажуй реальні інциденти до зовнішніх сервісів.

Перевір intake:

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_validate.py --file real_world\intake.jsonl --real-only

Нерозв'язані розбіжності не переходять до оцінювання. Вони залишаються в disagreement або pending, поки не буде окремого adjudication.

## 3. Сімейне розбиття та locked manifest

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_split.py --source real_world\intake.jsonl --out-dir real_world --require-real

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_manifest.py --verify --out-dir real_world

Розбиття відбувається цілими family_id і в часовому порядку UTC. Сімейства з однаковим часом упорядковуються за фіксованим seed. Manifest фіксує хеші файлів, розподіл сімейств та часи інцидентів.

Після блокування locked test не використовуй для підбору порогів, температур, категорій або конфігурації. Будь-яка зміна протоколу потребує нової версії та нового manifest.

Окремий locked legacy-зріз не входить до real-incident split.

## 4. Генерація прогнозів двома профілями

Генератор перевіряє locked manifest і hash конкретного split-файла. Він запускає один вибраний профіль і формує JSONL без копіювання тексту інциденту до prediction-файлу.

Stock multilingual:

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_predict.py --profile multilingual --split calibration --input real_world\calibration.jsonl --manifest real_world\split_manifest.json --out real_world\predictions\multilingual.calibration.jsonl

Спеціалізований fine-tune:

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_predict.py --profile laya-uk-tech-v1 --split calibration --input real_world\calibration.jsonl --manifest real_world\split_manifest.json --out real_world\predictions\laya-uk-tech-v1.calibration.jsonl

Повтори окремо для train, validation, calibration та locked_test, з правильними вхідними файлами й вихідними назвами.

Gold multi_cause та insufficient_info з анотації не передаються в inference signals. Це запобігає витоку міток у політику abstention. Кількість наявних redacted evidence fragments фіксується як спостережуваний сигнал.

## 5. Калібрування — окремо для кожної задачі

domain і failure отримують незалежні post-hoc temperature profiles. Сирові probability та confidence залишаються недоторканими.

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_calibration.py fit --predictions real_world\predictions\multilingual.calibration.jsonl --out real_world\calibration\multilingual.calibration_profile.json

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_calibration.py apply --predictions real_world\predictions\multilingual.calibration.jsonl --profile real_world\calibration\multilingual.calibration_profile.json --out real_world\predictions\multilingual.calibration.calibrated.jsonl --report real_world\reports\multilingual.calibration.calibration.json

Застосування до locked test дозволене тільки після фіксації calibration profile. Заборонено підбирати температуру за результатами locked test.

## 6. Abstention із незалежними порогами

Поріг confidence підбирається незалежно для domain та failure лише на calibration:

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_abstain.py fit --predictions real_world\predictions\multilingual.calibration.calibrated.jsonl --target-error 0.10 --min-coverage 0.40 --out real_world\calibration\multilingual.abstention.json

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_abstain.py apply --predictions real_world\predictions\multilingual.locked_test.calibrated.jsonl --policy real_world\calibration\multilingual.abstention.json --report real_world\reports\multilingual.locked_test.abstention.json

Можна задати окремі цільові ризики та coverage:

    --domain-target-error 0.10 --failure-target-error 0.08
    --domain-min-coverage 0.40 --failure-min-coverage 0.35

Результати: accepted, needs_review, insufficient_information, multiple_causes, conflicting_predictions.

Відсутні evidence metadata блокують прийняття рішення. Велика ймовірність другого класу сама по собі не означає кілька причин. Підозра на multi-cause має походити з окремого доступного intake signal або явної мітки unknown_or_multiple, а не з gold annotation.

## 7. Cost-sensitive evaluation і gates

    .\.venv-cu126\Scripts\python.exe real_world\tools\rw_cost.py --predictions real_world\predictions\multilingual.locked_test.calibrated.jsonl --policy real_world\calibration\multilingual.abstention.json --costs validation\cost_matrix.yaml --report real_world\reports\multilingual.locked_test.cost.json

Для фінальних gates потрібні:
- locked manifest із наявним sidecar SHA-256;
- точний manifest hash, зафіксований у validation/preregistered_gates.yaml;
- звіти обох профілів;
- окремий legacy locked report.

Якщо manifest hash порожній або дорівнює TO_BE_FILLED_AT_LOCK_TIME, gate evaluation завершується помилкою. Параметр --fixture-mode призначений лише для self-test штучного набору.

## 8. Два профілі на 4 ГБ VRAM

Конфігурація real_world/serving/profiles.yaml реєструє:
- multilingual — загальний профіль, доступний як ручний fallback;
- laya-uk-tech-v1 — вузький технічний профіль і автоматично завантажуваний default для локального serving/TUI;
- laya-uk-tech-v1-seed43 — вимкнений контрольний профіль.

Використовується max_loaded=1: сервер автоматично завантажує тільки laya-uk-tech-v1 під час старту. Для переходу на stock multilingual натисни F4, вибери профіль і натисни F5; Router вивантажить попередню модель перед завантаженням нової. Одночасне резидентне завантаження двох моделей не використовується, бо 4 ГБ VRAM не дають надійного запасу для цього сценарію.

    .\.venv-cu126\Scripts\python.exe real_world\serving\serve_profiles.py --health-only

HTTP API доступний тільки на loopback:

    .\.venv-cu126\Scripts\python.exe real_world\serving\serve_profiles.py --profiles real_world\serving\profiles.yaml --host 127.0.0.1 --port 8765

Cold load, warm-up, p50/p95, VRAM та swap A→B→A:

    .\.venv-cu126\Scripts\python.exe real_world\serving\bench_profiles.py --profiles real_world\serving\profiles.yaml --repeats 20 --out real_world\reports\serving_benchmark.json

HTTP-сервер не має автентифікації, тому віддалений bind навмисно заборонений.

## Структура

    REAL_WORLD_VALIDATION_PLAN.md
    TRAINING_REPORT.md
    THIRD_PARTY_NOTICES.md
    LICENSE
    LICENSES/Apache-2.0.txt
    real_world/
      ANNOTATION_GUIDE.md
      schema/incident.schema.json
      schema/templates/
      tools/rw_*.py
      tools/rw_predict.py
      serving/
      fixtures/                 # тільки штучні fixture
      train.jsonl
      validation.jsonl
      calibration.jsonl
      locked_test.jsonl         # порожній до появи реальних інцидентів
    validation/
      preregistered_gates.yaml
      cost_matrix.yaml

## Правила незмінності

- Stock multilingual не перезаписується.
- Fine-tune ніколи не реєструється під ім'ям multilingual.
- Немає навчання або зміни ваг у Real-World Validation.
- Синтетичні fixture не потрапляють до реальних split.
- Незалежні анотації не зливаються автоматично.
- Calibration та abstention налаштовуються тільки на calibration.
- Locked test не використовується для підбору.
- Реальні інциденти й prediction outputs залишаються локальними.
- Fixture self-test — доказ працездатності інструментів, не доказ якості Laya.

## 9. Ручне CPU-навчання через GitHub Actions

Додано окремий workflow для контрольованого head-only експерименту: [docs/GITHUB_ACTIONS_TRAINING.md](docs/GITHUB_ACTIONS_TRAINING.md).

Основний runner — стандартний GitHub-hosted `ubuntu-latest` без CUDA. Це відповідає нашому режиму `--freeze-encoder`: навчається лише decision head, encoder виконує CPU forward pass. Перший повний run виміряє фактичний час та RAM.

Workflow запускається тільки вручну з master, за замовчуванням виконує dry-run і вимагає окремого підтвердження перед навчанням на синтетичних даних. Для збереження результату hosted runner потрібен окремий opt-in на приватний Actions artifact зі строком зберігання 7 днів. Реальні інциденти та locked split-и workflow не читає й не завантажує.

## Походження інцидентів

У поточному відстежуваному наборі ще немає незалежно підтверджених реальних інцидентів. Старі приклади без перевірюваних першоджерел не є доказами реального походження та не можуть використовуватися для real-world split або оцінювання. Деталі перевірки: [PROVENANCE_AUDIT.md](PROVENANCE_AUDIT.md).
