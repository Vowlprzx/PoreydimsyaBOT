# -*- coding: utf-8 -*-
import datetime
import logging

from aiogram import F
from aiogram.types import CallbackQuery
from aiogram.fsm.context import FSMContext

from core import bot, dp, answer_lock
from database import SessionLocal, User, DungeonSession
from content.dungeons import DUNGEONS
from utils.keyboards import kb_question, kb_main
from services.dungeon import resolve_question, send_dungeon_question, finish_dungeon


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
            if not ds:
                return

            is_p1 = ds.player1_tg_id == cb.from_user.id
            if is_p1 and ds.player1_ready:
                return
            if (not is_p1) and ds.player2_ready:
                return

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
                await cb.message.edit_text(f"✅ Твой выбор: <b>{chosen_text}</b>\n\n⏳ Ждём выбора напарника...", reply_markup=None)
            except Exception:
                pass

            if ds.player1_ready and ds.player2_ready:
                await resolve_question(ds.id, s)


@dp.callback_query(F.data.startswith("dung_next_"))
async def cb_dung_next(cb: CallbackQuery):
    ds_id = int(cb.data.split("_")[-1])
    await cb.answer()
    try:
        await cb.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        if ds and ds.status == "active" and ds.current_phase == 1:
            ds.current_phase += 1
            ds.current_question = 0
            s.commit()

            try:
                await bot.send_message(ds.player1_tg_id, "Вы спускаетесь глубже...")
            except Exception:
                pass
            try:
                await bot.send_message(ds.player2_tg_id, "Вы спускаетесь глубже...")
            except Exception:
                pass

            await send_dungeon_question(ds_id)


@dp.callback_query(F.data.startswith("dung_drop_"))
async def cb_dung_drop(cb: CallbackQuery, state: FSMContext):
    ds_id = int(cb.data.split("_")[-1])
    await cb.answer("Вы бросили напарника", show_alert=True)
    try:
        await cb.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        if ds and ds.status == "active":
            p1_id = ds.player1_tg_id
            p2_id = ds.player2_tg_id

            s.query(DungeonSession).filter(
                ((DungeonSession.player1_tg_id == p1_id) | (DungeonSession.player2_tg_id == p1_id) |
                 (DungeonSession.player1_tg_id == p2_id) | (DungeonSession.player2_tg_id == p2_id)),
                DungeonSession.status == "active"
            ).update({"status": "finished"}, synchronize_session=False)

            for uid in [p1_id, p2_id]:
                u = s.query(User).filter_by(tg_id=uid).first()
                if u:
                    u.partner_tg_id = None
                    u.status = "active"

            s.commit()

            is_p1 = (cb.from_user.id == p1_id)
            dropper_text = "🏃 Вы бросили напарника и сбежали из подземелья. Рейд не засчитан."
            victim_text = "😱 Ваш напарник сбежал! Вам пришлось в одиночку выбираться из подземелья. Рейд не засчитан."

            dropper_id = cb.from_user.id
            victim_id = p2_id if is_p1 else p1_id

            try:
                await bot.send_message(dropper_id, dropper_text, reply_markup=kb_main())
            except Exception:
                pass
            try:
                await bot.send_message(victim_id, victim_text, reply_markup=kb_main())
            except Exception:
                pass

    await state.clear()