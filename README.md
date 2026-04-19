# Telegram VPN Shop + Remnawave

Бот на **Python 3.10+**, **aiogram 3.x**, **SQLite**, входящие обновления через **webhook** (aiohttp). Оплаты: **CryptoBot** (USDT/TON) и **Telegram Stars**. Панель: **Remnawave** через официальный SDK `remnawave`.

## Структура проекта

```
vpn21/
  main.py                 # запуск aiohttp + webhooks
  requirements.txt
  .env.example
  README.md
  bot/
    __init__.py
    config.py
    handlers/
      __init__.py
      user_router.py
      payment_router.py
      admin_router.py
    keyboards/
      inline.py
    middlewares/
      throttling.py
    services/
      remnawave_service.py
      cryptobot_service.py
      billing_service.py
      scheduler_service.py
    database/
      schema.sql
      db.py
      users_repo.py
      orders_repo.py
      payment_logs_repo.py
      promo_repo.py
    api/
      crypto_webhook.py
    utils/
      plans.py
      texts.py
  data/                   # SQLite (создаётся автоматически)
    bot.db
```

## Быстрый запуск

1. Создайте виртуальное окружение и установите зависимости:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Скопируйте `.env.example` в `.env` и заполните переменные (минимум `BOT_TOKEN`, `WEBHOOK_BASE_URL`, `REMNAWAVE_*`, при необходимости `CRYPTOBOT_TOKEN`, `ADMIN_IDS`).

3. Убедитесь, что на домене с **HTTPS** проксируются пути:

- `WEBHOOK_PATH_TELEGRAM` (по умолчанию `/webhook/telegram`) → порт приложения;
- `WEBHOOK_PATH_CRYPTO` (по умолчанию `/webhook/crypto`) → тот же порт.

4. Запуск:

```bash
python main.py
```

При старте бот вызывает `setWebhook` на `WEBHOOK_BASE_URL` + `WEBHOOK_PATH_TELEGRAM`. Для Crypto Pay в @CryptoBot укажите URL `WEBHOOK_BASE_URL` + `WEBHOOK_PATH_CRYPTO`.

## Переменные окружения

См. полный пример в [.env.example](.env.example).

## SQL-схема

Файл [bot/database/schema.sql](bot/database/schema.sql) создаётся через `executescript` при первом подключении к БД. Основные таблицы:

- `users` — профиль, рефералка, связка с Remnawave (`remnawave_uuid`, `rw_short_uuid`), срок подписки;
- `orders` — платежи (CryptoBot / Stars), статус `pending` / `paid`;
- `payment_logs` — сырые JSON webhook’ов и событий;
- `promocodes` — опциональные промокоды (заготовка, см. `promo_repo.py`);
- `notifications_sent` — чтобы не дублировать напоминания о продлении.

## Remnawave

1. В панели создайте **API Token** (раздел API Tokens).
2. В `.env` укажите:
   - `REMNAWAVE_BASE_URL` — корень панели, **без** `/api` (SDK сам добавит `/api`).
   - `REMNAWAVE_TOKEN` — токен (можно с префиксом `Bearer ` или без — SDK нормализует).
3. При необходимости задайте `REMNAWAVE_INTERNAL_SQUAD_UUIDS` — UUID внутренних сквадов через запятую (как в панели).
4. `REMNAWAVE_TRAFFIC_LIMIT_GB` — лимит трафика в гигабайтах; `0` = без лимита (поле не передаётся).

### Примеры REST-запросов (эквивалент SDK)

Замените `BASE` на `https://ваш-панель.tld/api`, `TOKEN` на ваш Bearer.

```http
POST BASE/users
Authorization: Bearer TOKEN
Content-Type: application/json

{"username":"tg123456789","expireAt":"2026-12-31T23:59:59.000Z","telegramId":123456789}
```

```http
PATCH BASE/users
Authorization: Bearer TOKEN
Content-Type: application/json

{"uuid":"...","expireAt":"2027-01-31T23:59:59.000Z"}
```

```http
DELETE BASE/users/{uuid}
Authorization: Bearer TOKEN
```

```http
GET BASE/users/{uuid}
Authorization: Bearer TOKEN
```

```http
GET BASE/sub/{shortUuid}/singbox
```

Подробнее см. комментарий в [bot/services/remnawave_service.py](bot/services/remnawave_service.py).

## CryptoBot (Crypto Pay)

1. Откройте @CryptoBot → **Crypto Pay** → создайте приложение, получите **API Token**.
2. В `.env`: `CRYPTOBOT_TOKEN=...`. Тест: `CRYPTOBOT_TESTNET=1` и URL `https://testnet-pay.crypt.bot`.
3. Включите **Webhooks** на URL `{WEBHOOK_BASE_URL}{WEBHOOK_PATH_CRYPTO}`.
4. Подпись заголовка `Crypto-Pay-Api-Signature` проверяется как в [bot/services/cryptobot_service.py](bot/services/cryptobot_service.py) (SHA256 от токена как ключ HMAC для тела).

Создание счёта в коде: `POST https://pay.crypt.bot/api/createInvoice` с JSON (см. `CryptoBotService.create_invoice`).

## Telegram Stars

- В @BotFather для бота должны быть включены платежи / цифровые товары (актуальные шаги см. в справке Telegram).
- В коде используется `currency="XTR"` и `provider_token=""` (модель для Stars в актуальном Bot API).

## Админ-команды

- `/admin` — меню (inline).
- `/find <id или часть username>` — поиск.
- `/extend <telegram_id> <days>` — продление в панели и в БД.
- `/block <telegram_id>` / `/unblock <telegram_id>` — disable/enable в Remnawave + флаг в SQLite.
- Рассылка: `/admin` → «Рассылка», затем одно текстовое сообщение; `/cancel` — сброс состояния.

## Поведение

- Пробный месяц: кнопка «Активировать бесплатный месяц» (без оплаты), один раз на пользователя.
- Рефералка: ссылка `https://t.me/<bot>?start=ref_<CODE>`. После **первой платной** покупки приглашённого пригласившему +7 дней (если у пригласившего есть пользователь в Remnawave).
- Напоминания: за 3 дня до даты окончания (по UTC-дате) и в день окончания; ключи уведомлений привязаны к дате окончания, чтобы при новом продлении снова отправитьось.

## Логи платежей

Все входящие webhook CryptoBot пишутся в `payment_logs` (сырой JSON).

## Ограничения и известные моменты

- Сумма «дохода» в админ-статистике — сумма поля `amount` по **всем** оплаченным заказам; USDT, TON и Stars смешаны как число (для реальной аналитики разделите по `pay_method` / `asset`).
- Промокоды: таблица и `promo_repo.py` есть; привязку к чек-ауту можно доработать под ваш UX.
- Для работы SQLite **нужен файловый путь** (`SQLITE_PATH` или `data/bot.db`), не `:memory:`: каждая операция открывает новое соединение.
