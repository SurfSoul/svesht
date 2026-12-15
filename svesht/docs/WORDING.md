# Свещ: Bulgarian wording

One voice across the interface, the website and the assistant. Change a term here first, then in `translations/desktop/bg.json` and `svesht/pipeline/glossary.csv`.

## Voice

- Polite plural imperative: Изберете, Опитайте отново, Обадете се на 112. No capitalised "Вие".
- Plain words a grandparent understands. Prefer спиране на тока to прекъсване на електрозахранването.
- Calm and short. No exclamation marks, no alarm.
- Quotation marks are „…“. The ellipsis is the single character `…`. Decimal comma: 7,7 GB.
- Buttons and menu items name the action as a noun or imperative: Изтегляне, Запазване на езика, Търси.

## Fixed terms

| English | Bulgarian | Note |
| --- | --- | --- |
| Setup | първоначална настройка | first run |
| Settings | Настройки | never "първоначална настройка" |
| library | библиотека | |
| Guides | Наръчници | not "ръководства" |
| Chat | Чат | |
| Videos | Видеоклипове | "Видео" for a single one |
| Map | Карта | |
| local AI | локален ИИ | "ИИ", not "AI" |
| AI model | ИИ модел | |
| offline | офлайн | |
| download | изтегляне | |
| install | инсталиране | |
| update | актуализация | |
| this computer | този компютър | |
| state (in Setup) | щат или област | Bulgaria has области |
| Appearance | Външен вид | |
| prompt (for an AI) | подкана | |
| pull request | заявка за сливане (pull request) | |
| Contribute | Включете се | |
| Saved | Запазени | |
| emergency number | номер за спешни повиквания | always 112 |
| machine translation | машинен превод | |
| source | източник | |
| not reviewed by a specialist | не е проверявано от специалист | |
| power cut | спиране на тока | |

## Fixed sentences

- Translation notice: **Машинен превод, непроверен от специалист.** Този текст е преведен автоматично от оригинала, посочен в края на страницата. При съмнение вижте оригинала. При спешен случай се обадете на 112.
- Medical disclaimer: Съдържанието не е проверено от медицински специалисти и не замества помощта на обучен човек. При спешен случай се обадете на 112.
- Tagline (draft): Свещ: библиотеката, която работи и без ток.

## Chat headings

These replace the three English headings the assistant uses. Change them in the system prompt and in `web/chat.js` together.

| English | Bulgarian |
| --- | --- |
| Not found in the library: | Няма го в библиотеката: |
| Sources disagree: | Източниците си противоречат: |
| My own reasoning (not from the library): | Мое собствено разсъждение (не е от библиотеката): |
