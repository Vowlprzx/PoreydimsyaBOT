# -*- coding: utf-8 -*-
import asyncio
import logging
import os

from dotenv import load_dotenv

load_dotenv()

from aiogram import F
from aiohttp import web

from config import PORT
from core import bot, dp

logging.basicConfig(level=logging.INFO)


async def health_check(request):
    return web.Response(text="Bot is alive!")


# ==== ХЕНДЛЕРЫ ====
# Порядок важен: catch_all — ПОСЛЕДНИМ (см. StateFilter(None))
from handlers import admin
from handlers import registration
from handlers import profile
from handlers import search
from handlers import dungeon
from handlers import catch_all  # noqa: F401

# ==== СЕРВИСЫ / БД (после хендлеров, чтобы dp уже существовал) ====
from database import init_db
from services.dungeon import timeout_worker


async def main():
    logging.info("Бот запускается…")

    init_db()

    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info(f"Web server started on port {PORT}")

    asyncio.create_task(timeout_worker())
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен")