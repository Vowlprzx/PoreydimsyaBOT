# -*- coding: utf-8 -*-
import datetime
import logging

from aiogram.filters import StateFilter
from aiogram import F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from core import bot, dp
from database import SessionLocal, DungeonSession
from utils.link_checker import contains_link
from utils.keyboards import kb_main
from services.users import get_user, is_user_ready_full
from services.dungeon import send_dungeon_question


@dp.message(StateFilter(None), F.text | F.photo)
async def catch_all_messages(msg: Message, state: FSMContext):
    # 1. ЗАПРЕТ ССЫЛОК (закрывает долг: ссылки в обмене сообщениями 2-й фазы)
    if contains_link(msg):
        await msg.answer("🚫 Ссылки, домены и @упоминания запрещены! Пожалуйста, общайся текстом.")
        return

    # 2. ОБМЕН СООБЩЕНИЯМИ В РЕЙДЕ (2-я фаза)
    with SessionLocal() as s:
        ds = s.query(DungeonSession).filter(
            ((DungeonSession.player1_tg_id == msg.from_user.id) | (DungeonSession.player2_tg_id == msg.from_user.id)) &
            (DungeonSession.status == "active") &
            (DungeonSession.msg_stage == 1)
        ).first()

        if ds:
            text = (msg.text or "").strip()[:100]
            if len(text) < 3 or text.isdigit():
                await msg.answer("❌ Пожалуйста, напиши что-нибудь осмысленное (минимум 3 символа).")
                return

            is_p1 = ds.player1_tg_id == msg.from_user.id
            if is_p1:
                ds.player1_msg = text
            else:
                ds.player2_msg = text

            ds.last_activity = datetime.datetime.utcnow()
            s.commit()

            p1_id = ds.player1_tg_id
            p2_id = ds.player2_tg_id
            p1_msg = ds.player1_msg
            p2_msg = ds.player2_msg
            ds_id = ds.id

            if p1_msg and p2_msg:
                with SessionLocal() as s2:
                    ds2 = s2.get(DungeonSession, ds_id)
                    if ds2:
                        ds2.msg_stage = 2
                        s2.commit()

                try:
                    await bot.send_message(p1_id, f"💬 Сообщение от напарника:\n\n{p2_msg}")
                except Exception:
                    pass
                try:
                    await bot.send_message(p2_id, f"💬 Сообщение от напарника:\n\n{p1_msg}")
                except Exception:
                    pass

                await send_dungeon_question(ds_id)
            else:
                await msg.answer("✅ Отправлено! Ждём ответ напарника.")
            return

    # 3. ЛОВУШКА ДЛЯ ОСТАЛЬНЫХ СООБЩЕНИЙ
    current_state = await state.get_state()
    if current_state is not None:
        return

    u = get_user(msg.from_user.id)
    if u and u.consent_given:
        if is_user_ready_full(u):
            await msg.answer("🤔 Не понимаю тебя. Вот главное меню:", reply_markup=kb_main())
        else:
            await msg.answer("Давай сначала закончим анкету. Нажми /start")
    else:
        await msg.answer("Нажми /start, чтобы начать.")