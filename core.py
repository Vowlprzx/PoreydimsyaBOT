# -*- coding: utf-8 -*-
import asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.bot import DefaultBotProperties
from config import BOT_TOKEN

if not BOT_TOKEN:
    print("❌ Ошибка: BOT_TOKEN не найден!")
    exit()

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

sent_questions = set()
match_lock = asyncio.Lock()
answer_lock = asyncio.Lock()