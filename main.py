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
from handlers import admin
from handlers import registration
from handlers.registration import send_quiz_question, send_tag_question


logging.basicConfig(level=logging.INFO)

if not BOT_TOKEN:
    print("❌ Ошибка: BOT_TOKEN не найден!")
    exit()


# ========== МЕНЮ ПРОФИЛЯ ==========
@dp.callback_query(F.data == "menu_profile")
async def cb_profile(cb: CallbackQuery):
    await cb.answer()
    u = get_user(cb.from_user.id)
    if not u or not u.consent_given:
        await cb.message.edit_text("Сначала /start")
        return
    
    clean_class_name = u.class_name.split(" ", 1)[-1]
    gender_str = u.gender if u.gender else "male"
    img_key = f"{clean_class_name}_{gender_str}"
    
    # ОТЛАДКА: Пишем в логи, какой ключ мы ищем
    logging.info(f"ПРОФИЛЬ: Ищем ключ картинки: '{img_key}'. Класс в базе: '{u.class_name}'")
    
    text = render_profile(u)
    
    try:
        await cb.message.delete()
    except Exception:
        pass
        
    if img_key in CLASS_IMAGES:
        try:
            await bot.send_photo(
                chat_id=cb.from_user.id, 
                photo=CLASS_IMAGES[img_key], 
                caption=text, 
                reply_markup=kb_profile()
            )
            return
        except Exception as e:
            logging.error(f"Ошибка фото в профиле: {e}")
            
    await bot.send_message(cb.from_user.id, text, reply_markup=kb_profile())

@dp.callback_query(F.data == "menu_back")
async def cb_back(cb: CallbackQuery):
    await cb.answer()
    u = get_user(cb.from_user.id)
    
    clean_class_name = u.class_name.split(" ", 1)[-1]
    gender_str = u.gender if u.gender else "male"
    img_key = f"{clean_class_name}_{gender_str}"
    
    text = render_profile(u)
    
    # Безопасное удаление
    try:
        await cb.message.delete()
    except Exception:
        pass
        
    if img_key in CLASS_IMAGES:
        try:
            await bot.send_photo(
                chat_id=cb.from_user.id, 
                photo=CLASS_IMAGES[img_key], 
                caption=text, 
                reply_markup=kb_main()
            )
            return
        except Exception as e:
            logging.error(f"Ошибка фото в меню: {e}")
            
    await bot.send_message(cb.from_user.id, text, reply_markup=kb_main())
    
@dp.callback_query(F.data == "menu_help")
async def cb_help(cb: CallbackQuery):
    await cb.answer()
    await cb.message.delete()
    await cb.message.answer(
        "? <b>Помощь</b>\n\n"
        "?? Найти напарника — ищем по городу, возрасту ±2 и общим тегам.\n"
        "?? Ежедневный вход — получай опыт за стрик.\n"
        "?? Профиль — уровень, теги, рэд флаги.\n\n"
        "Команды: /setname /setage /setcity /setkey /settaboo\n"
        "/reset /delete_me /support /privacy",
        reply_markup=kb_main(),
    )
    
@dp.callback_query(F.data == "menu_daily")
async def cb_daily(cb: CallbackQuery):
    await cb.answer()
    u = get_user(cb.from_user.id)
    now = datetime.datetime.utcnow()
    last = u.last_daily
    
    if last and (now - last).total_seconds() < 86400:
        await cb.answer("Ты уже забирал награду сегодня. Приходи завтра!", show_alert=True)
        return
        
    if last and (now - last).total_seconds() < 172800:
        u.daily_streak += 1
    else:
        u.daily_streak = 1
        
    reward = min(10 + (u.daily_streak - 1) * 10, 50)
    u.experience += reward
    u.last_daily = now
    save_user(u)
    
    try:
        await cb.message.delete() # Безопасное удаление
    except Exception:
        pass
        
    await cb.message.answer(
        f"?? <b>Ежедневный вход!</b>\n\n"
        f"?? Стрик: {u.daily_streak} дней\n"
        f"? +{reward} опыта\n\n"
        f"{render_profile(u)}",
        reply_markup=kb_main(),
    )
    
# ========== КОМАНДЫ И РЕДАКТИРОВАНИЕ ==========
@dp.message(Command("reset"))
async def cmd_reset(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("?? Состояние сброшено. Нажми /start", reply_markup=kb_main())

@dp.callback_query(F.data == "menu_delete")
async def cb_delete(cb: CallbackQuery):
    await cb.answer()
    with SessionLocal() as s:
        s.query(UserTag).filter_by(user_id=cb.from_user.id).delete()
        s.query(User).filter_by(tg_id=cb.from_user.id).delete()
        s.query(DungeonSession).filter(
            (DungeonSession.player1_tg_id == cb.from_user.id) |
            (DungeonSession.player2_tg_id == cb.from_user.id)
        ).delete(synchronize_session=False)
        s.commit()
        
    try:
        await cb.message.delete()
    except Exception:
        pass
        
    await cb.message.answer("?? Все твои данные удалены. Напиши /start, чтобы начать заново.")

@dp.message(Command("support"))
async def cmd_support(msg: Message):
    await msg.answer(f"?? Поддержка: {SUPPORT_EMAIL}")

@dp.message(Command("privacy"))
async def cmd_privacy(msg: Message):
    await msg.answer(f"?? Политика конфиденциальности:\n{POLICY_URL}")

@dp.callback_query(F.data == "menu_edit")
async def cb_edit(cb: CallbackQuery):
    await cb.answer()
    await cb.message.delete()
    await cb.message.answer("?? Что меняем?", reply_markup=kb_edit())

@dp.callback_query(F.data.startswith("edit_"))
async def cb_edit_field(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    field = cb.data.split("_", 1)[1]

    if field == "tags":
        await state.update_data(tag_cat=0, tag_chosen=[], all_tags=[], is_editing=True)
        await send_tag_question(cb, state)
        return
        
    if field == "borders":
        await state.update_data(rf_chosen=[], is_editing=True)
        await cb.message.delete()
        await cb.message.answer(
            "?? <b>Рэд флаги</b>\n\nВыбери до 2:",
            reply_markup=kb_red_flags(set()),
        )
        await state.set_state(Reg.red_flags)
        return
        
    await state.update_data(edit_field=field)
    prompts = {
        "nickname": "Новый ник (2–20 символов):",
        "age": "Новый возраст (18–99):",
        "city": "Новый город:",
        "mayak": "Новое требование к напарнику (5–200 символов):",
    }
    await cb.message.delete()
    await cb.message.answer(prompts.get(field, "Введи значение:"))
    await state.set_state(Edit.field)

@dp.message(Edit.field)
async def edit_save(msg: Message, state: FSMContext):
    data = await state.get_data()
    field = data.get("edit_field")
    text = (msg.text or "").strip()
    u = get_user(msg.from_user.id)
    if field == "nickname":
        if not (2 <= len(text) <= 20) or contains_link(text):
            await msg.answer("? Ник 2–20 символов, без ссылок.")
            return
        u.username = text
    elif field == "age":
        try:
            a = int(text)
            if not (18 <= a <= 99): raise ValueError
        except ValueError:
            await msg.answer("? Возраст 18–99.")
            return
        u.age = a
    elif field == "city":
        if len(text) < 2 or contains_link(text):
            await msg.answer("? Город 2–100 символов.")
            return
        u.city = text
    elif field == "mayak":
        if len(text) < 5 or contains_link(text):
            await msg.answer("? Требование 5–200 символов.")
            return
        u.mayak = text
    save_user(u)
    await state.clear()
    await msg.answer("? Готово!", reply_markup=kb_main())
    await msg.answer(render_profile(u), reply_markup=kb_profile())

@dp.message(Command("setname"))
async def cmd_setname(msg: Message, state: FSMContext):
    await state.update_data(edit_field="nickname")
    await msg.answer("Новый ник:")
    await state.set_state(Edit.field)

@dp.message(Command("setage"))
async def cmd_setage(msg: Message, state: FSMContext):
    await state.update_data(edit_field="age")
    await msg.answer("Новый возраст:")
    await state.set_state(Edit.field)

@dp.message(Command("setcity"))
async def cmd_setcity(msg: Message, state: FSMContext):
    await state.update_data(edit_field="city")
    await msg.answer("Новый город:")
    await state.set_state(Edit.field)

@dp.message(Command("setkey"))
async def cmd_setkey(msg: Message, state: FSMContext):
    await state.update_data(edit_field="mayak")
    await msg.answer("Новое требование к напарнику:")
    await state.set_state(Edit.field)

@dp.message(Command("settaboo"))
async def cmd_settaboo(msg: Message, state: FSMContext):
    await state.update_data(rf_chosen=[])
    await msg.answer("?? Рэд флаги (до 2):", reply_markup=kb_red_flags(set()))
    await state.set_state(Reg.red_flags)
    # ========== ТЕГИ ==========



QUIZ_SCORES = {}

def _uid_from(target) -> int:
    if isinstance(target, CallbackQuery):
        return target.from_user.id
    if target.from_user:
        return target.from_user.id
    return target.chat.id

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
