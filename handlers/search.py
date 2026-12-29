# -*- coding: utf-8 -*-
import asyncio

from aiogram import F
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext

from core import dp
from utils.keyboards import kb_main, kb_cancel_search
from services.users import get_user, save_user, is_user_ready_full
from services.matching import search_process


@dp.callback_query(F.data == "menu_search")
async def cb_search(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    u = get_user(cb.from_user.id)
    if not u or not u.consent_given:
        await cb.message.edit_text("Сначала /start")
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
        await cb.message.answer("❌ Сначала заполни анкету (/start).", reply_markup=kb_main())
        return

    u.status = "searching"
    save_user(u)

    try:
        await cb.message.delete()
    except Exception:
        pass

    msg = await cb.message.answer(
        "🔍 <b>Ищем напарника...</b>\n\nСтрогий поиск (город, возраст, интересы). Ждём 10 секунд...",
        reply_markup=kb_cancel_search(),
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
    except Exception:
        pass