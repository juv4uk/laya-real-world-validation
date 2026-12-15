# Повідомлення про сторонні компоненти та походження

Кореневий файл LICENSE містить п'ять положень ВОЛЬНОСТЕЙ для підтверджених оригінальних матеріалів цього репозиторію: авторського коду каркаса Real-World Validation, документації, схем, інструкцій, власних тестових fixture та конфігурацій, якщо конкретний файл не має окремого notice.

ВОЛЬНОСТІ не скасовують, не замінюють і не змінюють прав на сторонні програмні компоненти, моделі, ваги, токенізатори, дані або залежності.

## Laya 0.6.0 — код і модель

- Проєкт Laya: https://github.com/NandhaKishorM/laya
- Версія, на яку орієнтується робоче середовище: v0.6.0.
- Ліцензія вихідного коду Laya: Apache License 2.0.
- Upstream multilingual checkpoint: https://huggingface.co/convaiinnovations/laya
- Model card вказує apache-2.0 та прямо зазначає Apache 2.0 для ваг і пакета Laya.
- У звіті навчання зафіксовано encoder `jhu-clsp/mmBERT-base`; його upstream model card вказує ліцензію MIT.
- Копія MIT License для encoder `jhu-clsp/mmBERT-base` збережена в `LICENSES/MIT-mmBERT.txt`.

Копія Apache License 2.0 міститься в `LICENSES/Apache-2.0.txt`. Encoder `jhu-clsp/mmBERT-base` має окрему upstream MIT License; її копія — `LICENSES/MIT-mmBERT.txt`.

Дослідницькі fine-tuned checkpoint-и в artifacts/ походять від upstream multilingual checkpoint. Їх не слід трактувати як матеріали, що автоматично переходять під дію кореневих ВОЛЬНОСТЕЙ. Для відповідних ваг та похідних модельних артефактів зберігайте застосовні умови Apache-2.0, upstream attribution і будь-які notices, що супроводжують вихідну модель.

## Залежності та сторонні дані

Кожна встановлена залежність зберігає власну ліцензію. Її ліцензія не змінюється через наявність requirements, імпорт або використання в цьому репозиторії.

Реальні incident records не є публічним датасетом цього репозиторію. Вони можуть містити конфіденційні логи й приватні дані, тому за замовчуванням залишаються локальними та ігноруються Git. Перед окремою передачею або публікацією даних потрібні redaction, перевірка походження та окреме рішення щодо прав на ці дані.

## Правило межі

- Підтверджені авторські інструменти та документація цього репозиторію поширюються під ВОЛЬНОСТЯМИ.
- Laya software і multilingual checkpoint: Apache-2.0 відповідно до upstream notices.
- Encoder `jhu-clsp/mmBERT-base`: MIT відповідно до upstream model card і LICENSE.
- Інші сторонні компоненти та набори даних: їхні власні умови.
- Реальні інциденти: локальні дані; цей репозиторій не надає дозволу на їх публікацію.


Повний міжрепозиторний алгоритм застосування «ВОЛЬНОСТЕЙ»: [публічна політика ліцензування](https://github.com/juv4uk/pravda/blob/master/VOLNOSTI-POLICY.md).

## Ліцензія авторської роботи та сторонні компоненти

Кореневий [LICENSE](LICENSE) поширюється тільки на оригінальні авторські матеріали у підтвердженому scope. Laya/Apache-2.0, mmBERT/MIT, ваги, моделі, токенізатори, датасети та всі інші сторонні компоненти зберігають свої upstream-ліцензії, attribution і NOTICE; див. наведені вище записи.

Повна політика: [VOLNOSTI-AND-AUTHORSHIP.md](https://github.com/juv4uk/ecosystem/blob/master/docs/policy/VOLNOSTI-AND-AUTHORSHIP.md) та [VOLNOSTI-POLICY.md](https://github.com/juv4uk/pravda/blob/master/VOLNOSTI-POLICY.md).
