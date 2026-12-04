# Тестови профили за журито / Jury test accounts

Журито влиза с обикновени потребителски профили, които вече имат около шест седмици примерни записи. Те работят и в режим production (`APP_ENV=production`), за разлика от демо профила, който там е изключен.

The jury signs in with ordinary user accounts that already have about six weeks of sample entries. They work in production mode (`APP_ENV=production`), unlike the demo account, which is blocked there.

## Създаване / Create

```bash
flask seed --jury
```

- Създава 3 профила: `jury1@elix.example`, `jury2@elix.example`, `jury3@elix.example` (домейнът `elix.example` е запазен за примери и не е истинска поща).
- Друг брой: `flask seed --jury --jury-count 5` (от 1 до 5).
- Паролите са случайни. Показват се веднъж в конзолата и се записват във файла `submission/jury-accounts.txt`, **който git не качва**. Не изпращайте този файл заедно с кода.
- Нови пароли за всички профили: `flask seed --reset-jury` (данните на профилите се създават наново).

- Creates 3 accounts: `jury1@elix.example` to `jury3@elix.example` (`elix.example` is reserved for examples, not a real mailbox).
- Another number: `flask seed --jury --jury-count 5` (1 to 5).
- Passwords are random, shown once in the console and saved to `submission/jury-accounts.txt`, **which git ignores**. Never send that file with the code.
- New passwords for all of them: `flask seed --reset-jury` (their data is rebuilt).

## Изпращане на журито / Sending to the jury

Изпратете адреса на сайта и данните за вход по отделни канали (например адреса в официалното писмо, а паролите – по телефон или в отделно съобщение).

Send the site address and the sign-in details through separate channels.

## Какво е проверено / What is tested

`tests/test_api_jury.py` създава профилите на сървър в режим production и влиза с всеки от тях през истинския маршрут `POST /api/auth/login`. Проверява, че таблото и картата се отварят и че има примерни отметки, че бисквитката е защитена, че грешна парола се отказва, че профилите не виждат данните един на друг и че демо профилът остава изключен.

`tests/test_api_jury.py` creates the accounts on a production-mode server and signs in with each one through the real `POST /api/auth/login`. It checks that the dashboard and map open, that there are sample check-ins, that the cookie is secure, that a wrong password is refused, that the accounts cannot see each other's data, and that the demo account stays blocked.
