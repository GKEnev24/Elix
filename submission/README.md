# Elix – материали за конкурса / Competition submission

Тази папка събира всичко, което се изпраща към журито. Всеки ред има отговорник; когато файлът е готов, отговорникът го добавя на посочения път и отбелязва реда.

This folder collects everything sent to the jury. Each row has an owner; when the file is ready, the owner adds it at the given path and ticks the row.

Хранилище / Repository: https://github.com/GKEnev24/Elix
> Хранилището трябва да е публично или журито да бъде поканено като сътрудник. / The repository must be public, or the jury must be invited as collaborators.

## Списък / Checklist

| # | Документ / Item | Път / Path | Отговорник / Owner | Готово / Done |
|---|---|---|---|---|
| 1 | Документация на проекта (Приложение 1), до 5 страници A4, Times New Roman 12 pt, 1,5 реда | `submission/Elix.docx` | Backend | [ ] |
| 2 | Същата документация в PDF (проверка на броя страници) | `submission/Elix.pdf` | Backend | [ ] |
| 3 | Снимки на интерфейса (4–6 броя, PNG) | `submission/screenshots/` | Frontend | [ ] |
| 4 | Лиценз GNU GPL v3 | `LICENSE` | Backend | [x] |
| 5 | Лицензи на използваните библиотеки и ресурси | `submission/licences/THIRD_PARTY.md` | Backend | [x] |
| 6 | Условия за използване на AI модела (Gemma) | `submission/licences/MODEL.md` | AI | [x] |
| 7 | Инструкции за пускане и демонстрация | `submission/deployment/DEPLOYMENT.md` | Backend | [x] |
| 8 | Тестови профили за журито (как се създават и включват) | `submission/deployment/JURY_ACCOUNTS.md` | Backend + Database | [x] |
| 9 | База данни: схема и резервно копие (описание) | `submission/database/` | Database | [ ] |
| 10 | AI: как работи анализът, оценка, ограничения, безопасност | `submission/ai/README.md` (как работи) и `submission/ai/AI_EVALUATION.md` (от `scripts/ai_evaluation.py`) | AI | [x] |
| 11 | Архив с изходния код (`git archive`, без тайни) | `submission/Elix-source.zip` (създава се със `python scripts/make_source_package.py`; не се качва в git) | Backend | [x] скрипт |
| 12 | Връзка към хранилището | този файл | Backend | [x] |

## Данни за попълване / Placeholders to fill in

Тези данни не са известни на екипа, който пише кода. Потребителят трябва да ги попълни във всички документи, преди да изпрати материалите (търсете текста в квадратни скоби).

These details are not known to the people writing the code. Fill them in in every document before sending (search for the bracketed text).

| Поле / Field | Текст за търсене / Placeholder |
|---|---|
| Име на автор 1 (GKEnev24) | `[ИМЕ НА АВТОР 1]` |
| Име на автор 2 (MKPavlova24) | `[ИМЕ НА АВТОР 2]` |
| Училище | `[УЧИЛИЩЕ]` |
| Клас на автор 1 / автор 2 | `[КЛАС НА АВТОР 1]`, `[КЛАС НА АВТОР 2]` |
| Ръководител (име, длъжност) | `[РЪКОВОДИТЕЛ]` |
| Конкурс и категория | `[КОНКУРС И КАТЕГОРИЯ]` |
| Град и година | `[ГРАД]`, `[ГОДИНА]` |
| Имейл за контакт | `[ИМЕЙЛ ЗА КОНТАКТ]` |

## Правила / Rules

- Без пароли, ключове или файлове `.env` в тази папка. Паролите за тестовите профили се създават при `flask seed` и се записват само във файл, който не се качва в git.
- No passwords, keys or `.env` files in this folder. Jury account passwords are created by `flask seed` and written only to a git-ignored file.
