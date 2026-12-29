# -*- coding: utf-8 -*-
"""
БОТ "ПОРЕЙДИМСЯ" - ЧИСТАЯ ВЕРСИЯ
"""

import asyncio
import logging
import random
import datetime
import re
from utils.link_checker import contains_link
import os
import difflib
from dotenv import load_dotenv
load_dotenv()
from aiogram.filters import StateFilter
from aiogram import Bot, Dispatcher, F, types
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.bot import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Boolean,
    DateTime, BigInteger, ForeignKey, func
)
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv
from aiohttp import web
from content.class_images import CLASS_IMAGES
from content.dungeons import DUNGEONS
from content.quiz import ALL_BASE_CLASSES, HYBRIDS, QUIZ, get_hybrid_class
from content.cities import TRANSLIT_MAP, CITY_ALIASES, clean_city, standardize_city
from config import (
    BOT_TOKEN, DATABASE_URL, BOT_NAME, POLICY_URL,
    SUPPORT_EMAIL, TURN_TIMEOUT_SECONDS,
    MAX_PREMIUM_USERS_FIRST_1000, ADMIN_ID, PORT
)
from database import (
    engine, Base, SessionLocal,
    User, UserTag, DungeonSession, Partnership,
    init_db
)
from utils.helpers import calculate_level, progress_to_next_level, progress_bar
from content.tags import TAG_QUESTIONS, RED_FLAGS, MAX_RED_FLAGS
from utils.keyboards import (
    kb_consent, kb_main, kb_after_dungeon, kb_gender,
    kb_cancel_search, kb_profile, kb_edit, kb_tags,
    kb_red_flags, kb_question, kb_admin,
)
from services.users import (
    get_user, save_user, get_user_tags, get_red_flags,
    set_red_flags, is_user_ready_full, render_profile,
)
from core import bot, dp, sent_questions, match_lock, answer_lock
from services.dungeon import (
    send_dungeon_question, resolve_question,
    advance_phase, finish_dungeon, timeout_worker,
)
from services.matching import (
    find_partner, update_search_msg, search_process, start_dungeon_with,
)
from states import Reg, Edit, Exchange, AdminState
from handlers import profile
from handlers import admin
from handlers import registration
from handlers.registration import send_quiz_question, send_tag_question
from handlers import search
from handlers import dungeon

logging.basicConfig(level=logging.INFO)

if not BOT_TOKEN:
    print("❌ Ошибка: BOT_TOKEN не найден!")
    exit()


# ========== ВЕБ-СЕРВЕР И ЗАПУСК ==========
async def health_check(request):
    return web.Response(text="Bot is alive!")

from handlers import catch_all  # noqa: F401

async def main():
    logging.info("Бот запускается…")
    app = web.Application()
    app.router.add_get('/', health_check)
    runner = web.AppRunner(app)
    init_db()
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', PORT)
    await site.start()
    logging.info(f"Web server started on port {PORT}")

    asyncio.create_task(timeout_worker())
    await dp.start_polling(bot)
   

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен")
