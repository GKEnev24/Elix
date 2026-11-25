# Ръчни тестове на интерфейса

Изпълнени в **Google Chrome 158.0.8127.37** на 2026-11-25 срещу локално копие на приложението с примерните данни (демо потребител и нов тестов профил).
Всеки случай е изпълнен стъпка по стъпка в истински браузър; резултатът и снимките са записани при изпълнението.
Размери: **1280 px** (компютър) и **375 px** (телефон, мобилен режим). Език: BG и EN. Тема: светла и тъмна.

Нищо от тези тестове не извиква модела на ИИ. Частите, които го използват, са в отделната таблица по-долу.

| ID | Какво се проверява | Стъпки | Очакван резултат | Резултат | Дата | Браузър / размер | Бележки |
|---|---|---|---|---|---|---|---|
| UI-01 | Landing page loads and shows the promise | Отвори началната страница без вход. | Има едно заглавие h1 и бутон за регистрация; няма грешки в конзолата. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла |  |
| UI-02 | Language switch BG → EN keeps the page | Отвори „Вход“ на български и натисни „EN“. | Страницата остава „Вход“, но на английски; бутонът е „Sign in“. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла |  |
| UI-03 | Dark theme toggle is remembered after reload | Отвори „Вход“, натисни бутона за тема, презареди. | Тъмната тема остава след презареждане. | **Pass** | 2026-11-25 | Chrome · 1280 px · EN · светла |  |
| UI-04 | Register a new account and land on the dashboard | „Създай профил“: име, имейл, парола два пъти, изпрати. | Профилът е създаден и се отваря таблото. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла | test account tester1795575743@example.org |
| UI-05 | Wrong password shows an error; the right one signs in | Вход с грешна парола, после с вярната (375 px, тъмна тема). | Грешната парола показва съобщение и оставя на „Вход“; вярната отваря таблото. | **Pass** | 2026-11-25 | Chrome · 375 px · BG · тъмна |  |
| UI-06 | Signed-out visit to a private page goes to sign-in | Без вход отвори /journal. | Пренасочване към „Вход“ с ?next=/journal. | **Pass** | 2026-11-25 | Chrome · 1280 px · EN · светла |  |
| UI-07 | 10-second check-in with one hand at 375 px | 375 px: бутон „Запис“ → „Добре“ → едно чувство → „Запази“. | Прозорецът се затваря, показва се „Записано.“ и дните подред. | **Pass** | 2026-11-25 | Chrome · 375 px · BG · светла |  |
| UI-08 | Check-in dialog works with the keyboard only | Само с клавиатура: Tab до „Запис“, Enter, Enter, Escape. | Прозорецът се отваря, фокусът е в него, Escape го затваря. | **Pass** | 2026-11-25 | Chrome · 1280 px · EN · тъмна |  |
| UI-09 | Write a journal entry with AI analysis off | Нов профил без съгласие за ИИ: „Нов запис“, текст, „Запази“. | Записът се показва в дневника; анализ не се иска. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла | the new account has no AI consent, so no analysis was requested |
| UI-10 | Mood calendar: change month, add and remove a school event | „Настроение“: предишен и следващ месец; добави и изтрий училищно събитие „матура“. | Месецът се сменя; събитието се появява в списъка и календара и изчезва след изтриване. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла |  |
| UI-11 | Mood Map: week/month switch and share-image preview | 375 px, тъмна тема: „Карта на настроението“ → „Седмица“ → „Сподели картина“. | Адресът става ?period=week; отваря се преглед на картинката. | **Pass** | 2026-11-25 | Chrome · 375 px · BG · тъмна |  |
| UI-12 | Statistics show insight cards with days and confidence | „Прогноза“ на английски. | Има карти с наблюдения: „Based on N days“, увереност и думите „not that one causes the other“. | **Pass** | 2026-11-25 | Chrome · 1280 px · EN · светла | 5 insight cards (stored, template wording) |
| UI-13 | Experiments: tick and untick today | 375 px: „Експерименти“, отметни днешния ден, презареди, махни отметката. | Отметката се пази след презареждане и се маха. | **Pass** | 2026-11-25 | Chrome · 375 px · BG · светла |  |
| UI-14 | Privacy: data export downloads a JSON file | „Поверителност“ → „Изтегли всичките си данни“. | Изтегля се JSON файл с данните. | **Pass** | 2026-11-25 | Chrome · 1280 px · EN · тъмна | elix-data-2026-11-25.json, 16 top-level parts |
| UI-15 | App lock: turn on, lock screen, wrong and right PIN, turn off | Включи заключването с ПИН; изтекли 5 минути; грешен, после верен ПИН; изключи. | Показва се екран за заключване; грешният ПИН дава грешка; верният отключва; изключването работи. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла |  |
| UI-16 | Help page in English with the crisis numbers | 375 px, тъмна тема, английски: отвори /help без вход. | Има всички раздели и номерата 116 111 и 112; няма хоризонтално превъртане. | **Pass** | 2026-11-25 | Chrome · 375 px · EN · тъмна |  |
| UI-17 | No sideways scrolling on the main pages at 375 px (light) | 375 px, светла тема: отвори 12-те основни страници. | Нито една страница не е по-широка от екрана. | **Pass** | 2026-11-25 | Chrome · 375 px · BG · светла | 12 pages; the assistant and analysis pages were only opened, nothing was sent |
| UI-18 | No sideways scrolling on the main pages at 375 px (dark, EN) | 375 px, тъмна тема, английски: отвори 9 основни страници. | Нито една страница не е по-широка от екрана. | **Pass** | 2026-11-25 | Chrome · 375 px · EN · тъмна |  |
| UI-19 | Desktop pages render server-side data without waiting | 1280 px, тъмна тема: отвори таблото. | Данните идват със страницата (#page-data) и „Дни подред“ се вижда веднага. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · тъмна |  |
| UI-20 | Sign out returns to the landing page | 375 px: „Още“ → „Изход“, после отвори /dashboard. | Връща към началната страница; таблото иска вход. | **Pass** | 2026-11-25 | Chrome · 375 px · BG · светла |  |
| UI-21 | Repeated sign-ins are slowed down with a clear message | Много входове подред от един адрес. | Показва се „Твърде много опити. Опитай отново след N секунди“; след изчакване входът работи. | **Pass** | 2026-11-25 | Chrome · 1280 px · BG · светла | “Твърде много опити. Опитай отново след N секунди” appeared 2 times during the run; waiting and retrying worked |

**Общо: 21 от 21 минали.**

## Части, които използват ИИ

Тези потоци не са пускани ръчно, за да не се натоварва видеокартата. Проверяват се от автоматичните тестове с фалшив клиент на модела (`tests/`).

| ID | Поток | Резултат |
|---|---|---|
| AI-01 | Анализ на запис в дневника („Анализирай“) и картата с резултата | covered by automated fake-client tests |
| AI-02 | Поправяне на резултат от ИИ („Поправи“ → избор на емоции → запис) | covered by automated fake-client tests; the stored analysis is shown in screenshot 05 |
| AI-03 | Разговор с асистента и картата с отбелязаното | covered by automated fake-client tests |
| AI-04 | Обобщение за седмица/месец и препоръки на „Анализ“ и „Дейности“ | covered by automated fake-client tests |
| AI-05 | Преформулиране на наблюденията и предложенията за експерименти от модела | covered by automated fake-client tests; the cards on the screenshots use the fixed wording |

## Снимки като доказателство

- `evidence/JURY-dashboard.png`
- `evidence/UI-01-landing-bg-light.png`
- `evidence/UI-03-login-en-dark.png`
- `evidence/UI-07-quick-checkin-375.png`
- `evidence/UI-10-school-event.png`
- `evidence/UI-11-share-preview-375-dark.png`
- `evidence/UI-13-experiments-375.png`
- `evidence/UI-15-lock-screen.png`
- `evidence/UI-18-settings-375-dark-en.png`
- `evidence/UI-19-dashboard-desktop-dark.png`
## Проверка с профил на журито

На 2026-11-25 в Google Chrome, 1280 px, BG, срещу истинската база данни: вход като `jury1@elix.example` и обход на основните страници. Паролата е само в локалния `submission/jury-accounts.txt` и не е записана тук.

| Проверка | Резултат |
|---|---|
| Вход като jury1 | Pass |
| Табло: дни подред и 5 карти с наблюдения | Pass |
| Календар на настроението: 20 дни с отметки | Pass |
| Дневник: 40 записа на първата страница; етикетите на български | Pass |
| Запис в дневника със запазен анализ | Pass |
| Карта на настроението (колело) | Pass |
| Прогноза: карти с наблюдения | Pass |
| Експерименти: текущ и завършен, текстът на резултата без вътрешни имена | Pass |
| Поверителност: какво е записано и връзките към условията на Gemma | Pass |
| Помощ с номерата при криза | Pass |
| Настройки | Pass |
| Без грешки в скриптовете | Pass |
| Без заявки към модела на ИИ при обхода | Pass |

Снимка: `evidence/JURY-dashboard.png`.
