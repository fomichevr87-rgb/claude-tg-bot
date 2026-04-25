# claude-tg-bot

Личный Telegram-бот на базе Claude (Anthropic API). Один Python-файл, long-polling, никакого вебхука.

**Что умеет:**
- Многооборотный диалог с памятью контекста (последние 20 сообщений по умолчанию)
- Whitelist по Telegram user ID — никто кроме тебя не сможет жечь твои API-токены
- Команды `/start`, `/reset` (очистить контекст), `/id` (показать твой Telegram ID)
- Кеширование системного промпта через Anthropic prompt caching → дешевле
- Автоматически режет длинные ответы под лимит Telegram (4096 символов)

## Что нужно перед стартом

### 1. Telegram bot token

1. Открой [@BotFather](https://t.me/BotFather) в Telegram
2. `/newbot` → введи имя (любое) и username (должен заканчиваться на `bot`, например `roma_claude_bot`)
3. BotFather пришлёт токен вида `7123456789:AAH...` — сохрани

### 2. Anthropic API key

1. Зарегистрируйся на https://console.anthropic.com
2. **Plans & Billing** → пополни счёт (минимум $5 — хватит надолго)
3. **API Keys** → **Create Key** → скопируй `sk-ant-api03-...`
4. **Важно:** без билдинга ключ не будет работать

### 3. Свой Telegram user ID

Открой [@userinfobot](https://t.me/userinfobot) → `/start` → пришлёт твой `Id` (число).
Или сначала задеплой бот, потом в нём отправь `/id`.

## Деплой на Railway (рекомендую)

Railway — простейший вариант для долгоиграющего бота. Бесплатно ~$5 кредитов в месяц, бота на этих кредитах хватит надолго.

### Через GitHub (правильный путь)

1. Запушить этот код в свой GitHub-репо (см. ниже секцию «Запуск без GitHub»)
2. https://railway.app → **New Project** → **Deploy from GitHub repo**
3. Выбрать репо `claude-tg-bot`
4. **Settings → Variables** → добавить:
   - `TELEGRAM_TOKEN` = `7123...:AAH...`
   - `ANTHROPIC_API_KEY` = `sk-ant-api03-...`
   - `ALLOWED_USER_IDS` = твой Telegram ID (например `123456789`)
5. Railway сам соберёт и запустит. **Logs** должны показать `Bot starting | model=claude-sonnet-4-6 | whitelist=on`

Любой push в `main` будет автоматически перезапускать бот с новой версией.

### Без GitHub (Railway CLI)

```bash
npm install -g @railway/cli
railway login
railway init
railway up
# в дашборде Railway добавить env-vars
```

## Альтернативы Railway

| Платформа | Плюсы | Минусы |
| --- | --- | --- |
| **Railway** | Простейший, GitHub-интеграция, $5 кредитов | После исчерпания — платно |
| **Render** | Бесплатный tier | Worker засыпает после неактивности — пропустит сообщения |
| **Fly.io** | 3 free VMs, глобальный | Нужен свой Dockerfile |
| **VPS / Raspberry Pi** | Полный контроль, копейки | Надо самому следить за uptime |

Бот запускается обычным `python bot.py` — переносится куда угодно. Главное — long-running процесс с переменными окружения.

## Локальный запуск (для теста)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# заполни .env
export $(grep -v '^#' .env | xargs)
python bot.py
```

## Стоимость

Бот работает на **Claude Sonnet 4.6** по умолчанию. Цены (апрель 2026):

| Модель | Input | Output | Cached input |
| --- | --- | --- | --- |
| `claude-haiku-4-5-20251001` | $0.80/M | $4/M | $0.08/M |
| `claude-sonnet-4-6` (default) | $3/M | $15/M | $0.30/M |
| `claude-opus-4-7` | $15/M | $75/M | $1.50/M |

**Пример:** 30 сообщений в день, средняя длина 200 токенов запрос + 400 токенов ответ, на Sonnet — около **$2-5/месяц**.

Если денег жалко — переключись на Haiku, поставив `CLAUDE_MODEL=claude-haiku-4-5-20251001` в Railway env. В 4 раза дешевле, скорость выше, качество для повседневного чата приемлемое.

## Конфигурация

Все настройки через переменные окружения. См. `.env.example`.

| Var | Default | Что делает |
| --- | --- | --- |
| `TELEGRAM_TOKEN` | — | Обязательно. Из BotFather. |
| `ANTHROPIC_API_KEY` | — | Обязательно. Из console.anthropic.com. |
| `ALLOWED_USER_IDS` | пусто = публичный | Comma-separated user IDs. Без них любой найдёт бот → твой API будет жечь чужие. |
| `CLAUDE_MODEL` | `claude-sonnet-4-6` | Модель |
| `SYSTEM_PROMPT` | (RU-default) | Личность/роль бота |
| `MAX_HISTORY` | `20` | Сколько последних сообщений хранить в контексте |
| `MAX_TOKENS` | `2048` | Лимит длины ответа |

## Что внутри

```
claude-tg-bot/
├── bot.py              # вся логика (~150 строк)
├── requirements.txt    # python-telegram-bot 21 + anthropic SDK
├── Procfile            # для Railway/Heroku: worker: python bot.py
├── runtime.txt         # python-3.12
├── .env.example        # шаблон переменных окружения
├── .gitignore
└── README.md           # этот файл
```

## Лимиты v1 / возможные расширения

- Нет персистентного хранилища — после рестарта контекст сбрасывается. Для production добавить SQLite/Postgres.
- Нет streaming. Telegram поддерживает edit-message, можно стримить ответ. Усложнит код.
- Нет картинок. Claude умеет видеть фото, можно прикрутить через `MessageHandler(filters.PHOTO)` и multimodal API.
- Нет голоса. Можно прокрутить через Whisper-транскрипцию.
- Нет web search. Anthropic SDK поддерживает server-side `web_search` tool — можно добавить.
