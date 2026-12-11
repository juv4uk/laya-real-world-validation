# Ручне CPU fine-tuning Laya через GitHub Actions

Цей workflow запускає head-only fine-tuning на стандартному GitHub-hosted Linux CPU runner. Для першої перевірки не потрібні CUDA, NVIDIA driver або self-hosted runner.

Він є інструментом контрольованого дослідження, а не production-процесом. Workflow запускається тільки вручну через `workflow_dispatch` з гілки `master`. Push та pull request не запускають навчання.

> **Безпечний режим за замовчуванням:** `operation=dry-run`. Реальне навчання потребує `operation=train`, `confirm_synthetic_training=true` і `upload_checkpoint_artifact=true`. Encoder заморожений через `--freeze-encoder`; оновлюється тільки decision head.

## 1. Чому CPU runner достатній для першої спроби

Попередній fine-tuning:
- завантажував multilingual checkpoint із файлом ваг близько 644 МБ;
- використовував 126 train JSONL rows і 30 validation rows;
- мав 227 training items після calibration split;
- виконував 232 optimizer updates за 8 epochs;
- використовував `--freeze-encoder`, micro-batch 2 та grad accumulation 4.

Під час head-only fine-tuning encoder усе ще виконує forward pass, але його ваги не оновлюються і backward pass через encoder не потрібен. Отже, CPU може навчати класифікаційну голову без CUDA; головний невідомий параметр — час виконання. Саме його ми маємо виміряти на першому повному CPU run.

Для приватного репозиторію GitHub стандартний `ubuntu-latest` runner зараз має 2 vCPU, 8 GB RAM та 14 GB SSD. Це не GPU larger runner і не self-hosted машина.

Джерела:
- [Вибір runner та характеристики standard hosted runners](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job)
- [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [Laya 0.6.0 train CLI](https://github.com/NandhaKishorM/laya/blob/v0.6.0/laya/train_cli.py)

## 2. Вартість

Репозиторій приватний. GitHub-hosted CPU runner використовує включений compute allowance акаунта; після його вичерпання додаткова робота тарифікується. У поточній документації базовий Linux x64 runner має ставку $0.006 за хвилину. Фактичні умови залежать від плану та залишку квоти.

GitHub офіційно описує правила:
- [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- [Billing and usage](https://docs.github.com/en/actions/concepts/billing-and-usage)

Ми не задаємо автоматичного розкладу або запуску на push, щоб не витрачати квоту без явного ручного запуску.

## 3. Як запустити

1. Переконайся, що workflow уже є у гілці `master`.
2. Відкрий GitHub → Actions → **Laya manual CPU head-only fine-tuning** → Run workflow.
3. Branch: `master`.
4. Перший запуск:
   - `operation=dry-run`;
   - `seed=44`;
   - `confirm_synthetic_training=false`;
   - `upload_checkpoint_artifact=false`.
5. Dry-run перевірить CPU stack, dataset schema та параметри laya-train, але не завантажуватиме модельні ваги й не тренуватиме модель.
6. Для окремого повного експерименту на синтетичних даних:
   - вибери `operation=train`;
   - встанови `confirm_synthetic_training=true`;
   - встанови `upload_checkpoint_artifact=true`, щоб checkpoint не загубився після знищення тимчасового runner.

Починай із seed 44. Seeds 42 і 43 — історичні експерименти та контрольна реплікація.

## 4. Що workflow робить

- використовує стандартний `ubuntu-latest` CPU runner;
- створює ізольоване Python 3.12 середовище у `RUNNER_TEMP`;
- встановлює `torch==2.14.1` CPU build та `laya==0.6.0` через uv;
- обмежує BLAS/OpenMP до двох потоків відповідно до runner;
- кешує Hugging Face multilingual checkpoint між успішними запусками;
- перевіряє CPU runtime та виконує просту CPU tensor operation;
- перевіряє тільки tracked `data/train.jsonl` і `data/validation.jsonl`;
- приймає лише записи, де `meta.provenance=synthetic_authored`;
- обов'язково виконує `laya-train --dry-run`;
- у режимі train використовує `--base multilingual`, `--freeze-encoder`, `--loss soft-ce`, `--device cpu` та попередні параметри експерименту;
- після навчання завантажує новий checkpoint через `laya.load(..., device="cpu")` і перевіряє CPU placement.

Job має timeout 240 хвилин. Це верхня межа, а не прогноз часу виконання. Перший run також може витратити час на завантаження 644-МБ базового checkpoint; наступні запуски можуть використати Actions cache.

## 5. Куди потрапляє checkpoint

Hosted runner тимчасовий: після завершення job його диск знищується.

Тому для `operation=train` workflow вимагає окреме підтвердження `upload_checkpoint_artifact=true`. Результат буде опублікований як приватний GitHub Actions artifact зі строком зберігання 7 днів. Назва включає seed і run ID.

Checkpoint може мати розмір понад 640 МБ. Перевір доступну квоту Actions artifact storage у GitHub Billing перед повним навчанням. Ваги не комітяться в Git і не додаються до Git LFS.

Якщо не хочеш завантажувати checkpoint у GitHub, залишся на dry-run або використовуй окремо налаштований self-hosted runner із локальним сховищем — цей workflow зараз спеціально орієнтований на hosted CPU runner.

## 6. Захист даних і незмінність

Workflow використовує виключно:
- `data/train.jsonl`;
- `data/validation.jsonl`.

Він не читає:
- `real_world/intake.jsonl`;
- реальні train/validation/calibration/locked splits;
- predictions;
- legacy locked data;
- звіти реальних інцидентів.

Тому приватні інциденти не передаються в GitHub-hosted runner. У цьому workflow нема доступу на запис до repository contents, немає commit/push та немає автоматичного deploy.

Він також:
- не змінює stock multilingual checkpoint;
- не запускає повне encoder fine-tuning;
- не використовує синтетичний test split для налаштування;
- не змінює локальні Windows середовища;
- не встановлює CUDA;
- не створює concurrency-cancel policy.

## 7. Як тлумачити результат

Успішний dry-run доводить тільки те, що CPU середовище та навчальний dataset shape пройшли попередню перевірку.

Успішний train job доводить, що на цьому runner відбулося head-only навчання і checkpoint завантажується на CPU. Він **не** доводить покращення якості, production readiness або точність на реальних інцидентах.

Після першого запуску зафіксуй:
- фактичний час CPU training;
- максимальне використання RAM;
- розмір checkpoint artifact;
- чи завершилося навчання без помилок;
- результати незалежної оцінки тим самим evaluation protocol.

Поточні дані синтетичні. Real-World Validation залишається окремим процесом і не використовує цей workflow для автоматичного навчання на реальних записах.
