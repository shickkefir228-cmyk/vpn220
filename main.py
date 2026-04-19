"""
Точка входа: aiohttp + webhook Telegram + webhook CryptoBot.

Запуск:  python main.py
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bot.api.crypto_webhook import make_crypto_webhook
from bot.config import Settings
from bot.database.db import Database
from bot.handlers import setup_routers
from bot.middlewares import ThrottlingMiddleware
from bot.services.cryptobot_service import CryptoBotService
from bot.services.remnawave_service import RemnawaveService
from bot.services.scheduler_service import run_subscription_notifier


def create_app() -> web.Application:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    settings = Settings.from_env()
    db_path = os.getenv("SQLITE_PATH", str(ROOT / "data" / "bot.db"))
    db = Database(db_path)

    bot = Bot(settings.bot_token, default=DefaultBotProperties())
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.outer_middleware(ThrottlingMiddleware(settings))
    setup_routers(dp)

    rw = RemnawaveService(settings)
    crypto = CryptoBotService(settings)

    async def on_startup(_: web.Application) -> None:
        await bot.set_webhook(
            settings.telegram_webhook_url,
            secret_token=settings.webhook_secret_token,
            drop_pending_updates=True,
        )
        asyncio.create_task(run_subscription_notifier(bot, db, settings))

    app = web.Application()
    app.on_startup.append(on_startup)

    tg_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=settings.webhook_secret_token,
        settings=settings,
        db=db,
        rw=rw,
        crypto=crypto,
    )
    tg_handler.register(app, path=settings.webhook_path_telegram)
    app.router.add_post(
        settings.webhook_path_crypto,
        make_crypto_webhook(settings=settings, db=db, rw=rw, bot=bot),
    )
    setup_application(app, dp, bot=bot)
    return app


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    _settings = Settings.from_env()
    web.run_app(create_app(), host=_settings.host, port=_settings.port)
