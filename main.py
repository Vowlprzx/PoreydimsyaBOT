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


logging.basicConfig(level=logging.INFO)

if not BOT_TOKEN:
    print("❌ Ошибка: BOT_TOKEN не найден!")
    exit()


# ========== ПОИСК НАПАРНИКА ==========
@dp.callback_query(F.data == "menu_search")
async def cb_search(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    u = get_user(cb.from_user.id)
    
    if not u:
        await cb.message.answer("✨ Сначала заполни анкету (/start).")
        return
        
    if u.status == "searching":
        await cb.answer("Уже в поиске!", show_alert=True)
        return
        
    if u.status == "dungeon":
        await cb.answer("Ты сейчас в рейде!", show_alert=True)
        return
        
    if not is_user_ready_full(u):
        try:
            await cb.message.delete()
        except Exception:
            pass
        await cb.message.answer("✨ Сначала заполни анкету (/start).", reply_markup=kb_main())
        return
        
    u.status = "searching"
    save_user(u)
    
    try:
        await cb.message.delete()
    except Exception:
        pass
        
    msg = await cb.message.answer(
        "✨ <b>Ищем напарника...</b>\n\nСтрогий поиск (город, возраст, интересы). Ждём 10 секунд...",
        reply_markup=kb_cancel_search()
    )
    
    asyncio.create_task(search_process(u.tg_id, msg.chat.id, msg.message_id))



@dp.callback_query(F.data == "menu_cancel_search")
async def cb_cancel_search(cb: CallbackQuery):
    await cb.answer("Поиск отменен")
    u = get_user(cb.from_user.id)
    if u and u.status == "searching":
        u.status = "idle"
        save_user(u)
    try:
        await cb.message.delete()
    except: pass

@dp.callback_query(F.data.startswith("q_"))

async def cb_answer(cb: CallbackQuery):
    await cb.answer()
    i = int(cb.data.split("_")[1])
    
    async with answer_lock:
        with SessionLocal() as s:
            ds = s.query(DungeonSession).filter(
                ((DungeonSession.player1_tg_id == cb.from_user.id) | (DungeonSession.player2_tg_id == cb.from_user.id)) &
                (DungeonSession.status == "active")
            ).first()
            if not ds: return
            
            is_p1 = ds.player1_tg_id == cb.from_user.id
            if is_p1 and ds.player1_ready: return
            if (not is_p1) and ds.player2_ready: return
            
            theme = DUNGEONS[ds.theme_key]
            phase = theme["phases"][ds.current_phase - 1]
            q = phase["questions"][ds.current_question]
            chosen_text = q["options"][i]["text"]
            
            if is_p1:
                ds.player1_answer = i
                ds.player1_ready = True
            else:
                ds.player2_answer = i
                ds.player2_ready = True
            ds.last_activity = datetime.datetime.utcnow()
            s.commit()
            
            try:
                await cb.message.edit_text(f"? Твой выбор: <b>{chosen_text}</b>\n\n? Ждём выбора напарника...", reply_markup=None)
            except Exception:
                pass
                
            if ds.player1_ready and ds.player2_ready:
                await resolve_question(ds.id, s)
            


@dp.callback_query(F.data.startswith("dung_next_"))
async def cb_dung_next(cb: CallbackQuery):
    ds_id = int(cb.data.split("_")[-1])
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None) 
    
    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        if ds and ds.status == "active" and ds.current_phase == 1:
            ds.current_phase += 1
            ds.current_question = 0
            s.commit()
            
            try: await bot.send_message(ds.player1_tg_id, "Вы спускаетесь глубже...")
            except: pass
            try: await bot.send_message(ds.player2_tg_id, "Вы спускаетесь глубже...")
            except: pass
            
            await send_dungeon_question(ds_id)

@dp.callback_query(F.data.startswith("dung_drop_"))
async def cb_dung_drop(cb: CallbackQuery, state: FSMContext):
    ds_id = int(cb.data.split("_")[-1])
    await cb.answer("Вы бросили напарника", show_alert=True)
    await cb.message.edit_reply_markup(reply_markup=None)
    
    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        if ds and ds.status == "active":
            p1_id = ds.player1_tg_id
            p2_id = ds.player2_tg_id
            
            # 1. ЗАКРЫВАЕМ ВООБЩЕ ВСЕ АКТИВНЫЕ РЕЙДЫ ЭТИХ ДВУХ ИГРОКОВ (чтобы ничего не висело)
            s.query(DungeonSession).filter(
                ((DungeonSession.player1_tg_id == p1_id) | (DungeonSession.player2_tg_id == p1_id) |
                 (DungeonSession.player1_tg_id == p2_id) | (DungeonSession.player2_tg_id == p2_id)),
                DungeonSession.status == "active"
            ).update({"status": "finished"}, synchronize_session=False)

                                   # 2. ОЧИЩАЕМ НАПАРНИКОВ И СТАТУС У ОБОИХ
            for uid in [p1_id, p2_id]:
                u = s.query(User).filter_by(tg_id=uid).first()
                if u:
                    u.partner_tg_id = None
                    u.status = "active"  # <--- СБРАСЫВАЕМ СТАТУС "dungeon" НА "active"
            
            s.commit()
            # 3. РАЗНЫЙ ТЕКСТ
            is_p1 = (cb.from_user.id == p1_id)
            
            dropper_text = "🏃 Вы бросили напарника и сбежали из подземелья. Рейд не засчитан."
            victim_text = "😱 Ваш напарник сбежал! Вам пришлось в одиночку выбираться из подземелья. Рейд не засчитан."
            
            dropper_id = cb.from_user.id
            victim_id = p2_id if is_p1 else p1_id
            
            try: await bot.send_message(dropper_id, dropper_text, reply_markup=kb_main())
            except Exception: pass
            try: await bot.send_message(victim_id, victim_text, reply_markup=kb_main())
            except Exception: pass
            
    # Очищаем состояние у того, кто нажал (чтобы он не завис в состоянии "в данже")
    await state.clear()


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
