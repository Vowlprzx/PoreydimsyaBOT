# -*- coding: utf-8 -*-
import asyncio
import logging

from aiogram import F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy import func

from core import bot, dp
from config import ADMIN_ID
from database import SessionLocal, User, DungeonSession
from utils.keyboards import kb_admin, kb_main
from states import AdminState


@dp.message(Command("admin"))
async def cmd_admin(msg: Message):
    if msg.from_user.id != ADMIN_ID:
        return
    await msg.answer("👑 <b>Добро пожаловать в админ-панель!</b>\nВыбери действие:", reply_markup=kb_admin())


@dp.callback_query(F.data == "admin_stats")
async def cb_admin_stats(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        return

    with SessionLocal() as s:
        total_users = s.query(User).count()
        active_users = s.query(User).filter(User.status != "idle").count()
        total_dungeons = s.query(DungeonSession).count()
        finished_dungeons = s.query(DungeonSession).filter(DungeonSession.status == "finished").count()

        top_cities = s.query(User.city, func.count(User.id)).group_by(User.city).order_by(func.count(User.id).desc()).limit(3).all()
        cities_text = "\n".join([f"  • {city}: {count}" for city, count in top_cities if city])

    text = (
        f"📊 <b>Статистика бота</b>\n\n"
        f"👥 Всего пользователей: {total_users}\n"
        f"⚔️ Сейчас в игре: {active_users}\n\n"
        f"🏁 Всего сессий: {total_dungeons}\n"
        f"✅ Завершено рейдов: {finished_dungeons}\n\n"
        f"🏙 <b>Топ-3 города:</b>\n{cities_text}"
    )
    await cb.message.edit_text(text, reply_markup=kb_admin())


@dp.callback_query(F.data == "admin_broadcast")
async def cb_admin_broadcast(cb: CallbackQuery, state: FSMContext):
    if cb.from_user.id != ADMIN_ID:
        return
    await cb.message.edit_text("📢 Отправь мне текст, который нужно разослать ВСЕМ пользователям.\n\nДля отмены напиши /cancel")
    await state.set_state(AdminState.broadcast)


@dp.message(AdminState.broadcast)
async def do_broadcast(msg: Message, state: FSMContext):
    if msg.from_user.id != ADMIN_ID:
        return
    if msg.text == "/cancel":
        await state.clear()
        await msg.answer("Рассылка отменена.", reply_markup=kb_main())
        return

    text_to_send = msg.text
    with SessionLocal() as s:
        users = s.query(User).all()
        user_ids = [u.tg_id for u in users]

    await msg.answer(f"🚀 Начинаю рассылку для {len(user_ids)} пользователей...")

    success = 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, text_to_send)
            success += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass

    await state.clear()
    await msg.answer(f"✅ Рассылка завершена! Успешно доставлено: {success} из {len(user_ids)}.")