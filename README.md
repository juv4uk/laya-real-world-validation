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

Цей репозиторій містить два окремі результати:

1. Дослідницький head-only fine-tuning мультимовної Laya для українських та англомовних технічних інцидентів: папка artifacts/laya-multilingual-uk-tech-v1 (seed 42) і контроль seed 43. Звіт: TRAINING_REPORT.md.
2. Локальний каркас **Real-World Validation** для збору, розмітки, розділення, калібрування та чесного оцінювання реальних інцидентів без перенавчання або зміни ваг. План: REAL_WORLD_VALIDATION_PLAN.md.

Оригінальна модель `multilingual` залишається окремим загальним профілем для ручного вибору. Локальний serving/TUI за замовчуванням автоматично завантажує `laya-uk-tech-v1` для технічних інцидентів (задачі `domain` та `failure`); `multilingual` не завантажується під час старту. Одночасно резидентна лише одна модель (`max_loaded=1`), а перемикання профілю вивантажує попередню.

> **Поточний стан:** реальних інцидентів ще немає. Split-файли не зберігаються в Git: `rw_split.py` створить `real_world/train.jsonl`, `validation.jsonl`, `calibration.jsonl` і `locked_test.jsonl` локально після появи adjudicated real incidents. Ці шляхи ігноруються Git, щоб не публікувати приватні журнали. Усі fixture-перевірки тестують інфраструктуру, а не якість моделі.

## Мови документації

Цей файл — основний README українською. Англійська копія: README.en.md.

## Ліцензія, авторство та походження

Оригінальний framework-код Real-World Validation, власні схеми, інструкції, fixture та конфігурації, на які автор має права, поширюються під ВОЛЬНІСТЮ ([канонічний текст](LICENSE)). Кореневий LICENSE не переліцензовує модель Laya, upstream source/checkpoints, encoder, токенізатор, ваги, зовнішні датасети або залежності.

- Laya source та upstream multilingual checkpoint — Apache-2.0 за upstream notices.
- Encoder `jhu-clsp/mmBERT-base` — MIT за його upstream model card і окремою копією LICENSE.
- Fine-tuned checkpoints і похідні модельні артефакти зберігають застосовні upstream умови, attribution та notices.
- Реальні інциденти й приватні журнали не є публічним датасетом і не стають авторською роботою через локальне зберігання.

Переваги задуму ВОЛЬНОСТІ — короткий людяний текст, свобода вивчення/зміни/творення нового, взаємність волі, рівність автора й отримувача, повага до наступників і прагнення зменшувати залежність. Це етичні переваги, не додаткові юридичні дозволи чи гарантії. Повні правила: [VOLNOST-POLICY.md](https://github.com/juv4uk/pravda/blob/master/VOLNOST-POLICY.md).


## Ліцензія, авторство та походження

Оригінальний framework-код Real-World Validation, власні схеми, інструкції, fixture та конфігурації, на які автор має права, поширюються під ВОЛЬНІСТЮ ([канонічний текст](LICENSE)). Кореневий LICENSE не перелiцензовує модель Laya, upstream source/checkpoints, encoder, токенізатор, ваги, зовнішні датасети або залежності.

- Laya source та upstream multilingual checkpoint — Apache-2.0 за upstream notices.
- Encoder `jhu-clsp/mmBERT-base` — MIT за його upstream model card і окремою копією LICENSE.
- Fine-tuned checkpoints і похідні модельні артефакти зберігають застосовні upstream умови, attribution та notices.
- Реальні інциденти й приватні журнали не є публічним датасетом і не стають авторською роботою через локальне зберігання.

Переваги задуму ВОЛЬНОСТІ — короткий людяний текст, свобода вивчення/зміни/творення нового, взаємність волі, рівність автора й отримувача, повага до наступників і прагнення зменшувати залежність. Це етичні переваги, не додаткові юридичні дозволи чи гарантії. Повні правила: [VOLNOST-POLICY.md](https://github.com/juv4uk/pravda/blob/master/VOLNOST-POLICY.md).
