# Ручне head-only навчання Laya через GitHub Actions

Цей workflow — інструмент контрольованого дослідження, а не production-процес. Він запускається тільки вручну через workflow_dispatch з гілки master. Push та pull request не запускають навчання.

> **Безпечний режим за замовчуванням:** operation=dry-run. Реальне навчання потребує operation=train і confirm_synthetic_training=true. Навчається лише decision head із --freeze-encoder; encoder та stock checkpoint не перезаписуються.

## 1. Рекомендований варіант зараз: власний Windows GPU runner

Поточна машина вже перевірена з такими параметрами:

- NVIDIA GTX 1050 Ti, 4 GB, compute capability 6.1;
- драйвер 582.78;
- PyTorch 2.14.1+cu126, CUDA 12.6;
- Laya 0.6.0;
- успішний CUDA smoke test та inference на cuda:0.

У GitHub відкрий:

**Settings → Actions → Runners → New self-hosted runner → Windows → x64**

Завантаж runner за інструкціями GitHub. Під час конфігурації додай custom label laya-gpu. Windows та x64 labels GitHub додає автоматично.

Приклад команди конфігурації (токен треба отримати в GitHub UI):

~~~powershell
.\config.cmd --url https://github.com/juv4uk/laya-real-world-validation --token <TEMPORARY_TOKEN> --labels laya-gpu
~~~

Не вставляй тимчасовий токен у чат, workflow, README або репозиторій.

Запускай runner під тим самим Windows-обліковим записом, де доступний NVIDIA driver і де має зберігатися результат. Якщо встановлюєш runner як службу, перевір її Log On account: служба не обов'язково використовує твій профіль Windows або його Hugging Face cache.

Вимоги:
- runner має бути online та idle;
- nvidia-smi повинен працювати від імені runner account;
- labels мають містити self-hosted, windows, x64, laya-gpu;
- не дозволяй цьому runner виконувати довільні workflow з неперевірених fork або pull request.

Для self-hosted runner checkpoint за замовчуванням залишається локально:

~~~text
%USERPROFILE%\LayaTrainingRuns\run-<run-id>-attempt-<attempt>-seed-<seed>\
~~~

GitHub не виставляє плату за хвилини GitHub-hosted runner у цьому варіанті; власник оплачує електроенергію та утримання власної машини.

## 2. На майбутнє: GitHub-hosted GPU larger runner

GitHub документує GPU larger runners із NVIDIA Tesla T4 16 GB. Вони доступні організаціям на відповідних планах GitHub Team або GitHub Enterprise Cloud. Цей репозиторій зараз належить особистому акаунту, тому hosted GPU larger runner не слід вважати доступним у поточній конфігурації.

Щоб скористатися ним:
1. Репозиторій має бути в організації з відповідним планом та доступом до larger runners.
2. В організації створюється Windows GPU larger runner із назвою/label laya-gpu-t4-windows.
3. У workflow вибирається runner_target=github-larger-gpu.

Документація:
- [GPU larger runners](https://docs.github.com/en/actions/reference/runners/larger-runners)
- [Керування larger runners](https://docs.github.com/en/actions/how-tos/manage-runners/larger-runners)
- [Тарифи larger runners](https://docs.github.com/en/billing/reference/actions-runner-pricing)

Поточні опубліковані ставки для T4 larger runners: Linux — $0.052/хв, Windows — $0.102/хв. Перед запуском перевір тариф та доступність у GitHub Billing: вони залежать від плану й налаштувань організації.

GitHub-hosted runner є тимчасовим. Тому workflow блокує реальне навчання на ньому, якщо upload_checkpoint_artifact не ввімкнено. Це окрема згода на відправлення отриманих ваг у приватний GitHub Actions artifact. Артефакт зберігається 7 днів; це не commit і не Git LFS. Якщо не хочеш передавати ваги GitHub, використовуй self-hosted runner і залишай checkbox вимкненим.

## 3. Як запускати

1. Переконайся, що workflow присутній у master.
2. GitHub → Actions → **Laya manual head-only fine-tuning** → Run workflow.
3. Branch: master.
4. Перший запуск:
   - runner_target=self-hosted-gpu;
   - operation=dry-run;
   - seed=44;
   - обидва checkbox — false.
5. Переконайся, що dry-run пройшов та CUDA 12.6 GPU smoke test успішний.
6. Лише для окремого експерименту на синтетичних даних вибери operation=train і явно підтверди confirm_synthetic_training.

Workflow завжди:
- перевіряє, що запущений з master;
- створює окреме тимчасове Python 3.12 середовище;
- встановлює torch 2.14.1 із CUDA 12.6 та laya 0.6.0;
- перевіряє nvidia-smi, CUDA runtime, реальну GPU-операцію та версії;
- перевіряє, що train і validation записи позначені synthetic_authored;
- виконує обов'язковий laya-train --dry-run;
- у режимі train використовує multilingual, --freeze-encoder, soft-CE та зафіксовані параметри;
- перевіряє, що checkpoint завантажується через laya.load(..., device="cuda") і має параметри на CUDA.

## 4. Дані та незмінність

Workflow використовує тільки tracked файли:
- data/train.jsonl;
- data/validation.jsonl.

Кожний рядок має містити meta.provenance=synthetic_authored. Workflow **не читає** real_world/intake.jsonl, реальні split-и, predictions, calibration або locked test. Реальні дані не передаються runner-у і не завантажуються як artifacts.

Workflow:
- не змінює .venv, .venv-cu126, системний Python або CUDA;
- не змінює stock multilingual checkpoint;
- не запускає повне encoder fine-tuning;
- не використовує test split для підбору;
- не комітить ваги до Git;
- не має автоматичного deploy;
- не має concurrency-cancel policy: окремі ручні запуски не скасовують один одного.

Self-hosted результат за замовчуванням залишається на локальному диску. Якщо ввімкнути upload_checkpoint_artifact, checkpoint буде передано в GitHub Actions artifact — це свідомий виняток, не поведінка за замовчуванням.

## 5. Межі

Успішний job доводить, що навчальний контур виконався, а checkpoint завантажується. Він **не** доводить поліпшення якості, production readiness або достовірність на реальних інцидентах. Поточний датасет синтетичний.

Реальне навчання на реальних даних можливе тільки після окремого збору, анотації, locked split, калібрування та preregistered Real-World Validation.

На першому етапі достатньо dry-run для перевірки runner і середовища.
