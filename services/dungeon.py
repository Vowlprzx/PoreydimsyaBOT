# -*- coding: utf-8 -*-
import asyncio
import datetime
import logging

from core import bot, sent_questions
from database import SessionLocal, User, DungeonSession
from content.dungeons import DUNGEONS
from utils.keyboards import kb_question, kb_after_dungeon, kb_main
from config import TURN_TIMEOUT_SECONDS


async def send_dungeon_question(ds_id: int):
    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        if not ds or ds.status != "active":
            return

        key = f"{ds_id}_{ds.current_phase}_{ds.current_question}"
        if key in sent_questions:
            return
        sent_questions.add(key)

        theme = DUNGEONS[ds.theme_key]
        phase = theme["phases"][ds.current_phase - 1]

        if ds.current_question == 0:
            intro = f"{phase['name']}\n\n{phase['intro']}"
            for tg in (ds.player1_tg_id, ds.player2_tg_id):
                try:
                    await bot.send_message(tg, intro)
                except Exception:
                    pass

        q_list = phase["questions"]
        if ds.current_question >= len(q_list):
            await advance_phase(ds_id)
            return

        q = q_list[ds.current_question]
        ds.player1_answer = None
        ds.player2_answer = None
        ds.player1_ready = False
        ds.player2_ready = False
        ds.last_activity = datetime.datetime.utcnow()
        s.commit()

        for tg in (ds.player1_tg_id, ds.player2_tg_id):
            try:
                await bot.send_message(tg, q["text"], reply_markup=kb_question(q["options"]))
            except Exception as e:
                logging.error(f"Ошибка отправки вопроса: {e}")


async def resolve_question(ds_id: int, s):
    ds = s.get(DungeonSession, ds_id)
    theme = DUNGEONS[ds.theme_key]
    phase = theme["phases"][ds.current_phase - 1]
    q = phase["questions"][ds.current_question]
    a1, a2 = ds.player1_answer, ds.player2_answer
    soft1 = q["options"][a1]["soft"]
    soft2 = q["options"][a2]["soft"]

    if a1 == a2:
        kind, match = "same", 1
    elif soft1 == soft2:
        kind, match = "soft", 1
    else:
        kind, match = "mixed", 0

    bridge = q["bridges"][kind]
    if ds.current_phase == 1:
        ds.phase1_matches += match
    elif ds.current_phase == 2:
        ds.phase2_matches += match
    else:
        ds.phase3_matches += match

    if ds.current_question == theme.get("flag_question") and not ds.flag_early_choice:
        ds.flag_early_choice = str(a1)

    flag_effects = theme.get("flag_effects", {})
    add_text = ""
    if ds.flag_early_choice in flag_effects:
        eff = flag_effects[ds.flag_early_choice]
        if eff["target_question"] == ds.current_question:
            add_text = "\n\n" + eff["add_text"]

    ds.current_question += 1
    ds.last_activity = datetime.datetime.utcnow()
    s.commit()

    for tg in (ds.player1_tg_id, ds.player2_tg_id):
        try:
            await bot.send_message(tg, bridge + add_text)
        except Exception:
            pass

    if ds.current_phase == 2 and ds.current_question >= len(phase["questions"]):
        ds.msg_stage = 1
        s.commit()
        for tg in (ds.player1_tg_id, ds.player2_tg_id):
            try:
                await bot.send_message(tg, "💬 Теперь вы можете обменяться одним сообщением. Напиши что-нибудь напарнику (до 100 символов).")
            except Exception:
                pass
        return

    if ds.current_question >= len(phase["questions"]):
        await advance_phase(ds_id, s)
    else:
        await send_dungeon_question(ds_id)


async def advance_phase(ds_id: int, s=None):
    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        if not ds or ds.status != "active":
            return

        if ds.current_phase == 1:
            u1 = s.query(User).filter_by(tg_id=ds.player1_tg_id).first()
            u2 = s.query(User).filter_by(tg_id=ds.player2_tg_id).first()

            if u1 and u2:
                flags1 = ", ".join([x for x in u1.red_flags.split("|") if x]) if u1.red_flags else "—"
                flags2 = ", ".join([x for x in u2.red_flags.split("|") if x]) if u2.red_flags else "—"

                text1 = f"🌙 <b>Ночь спускается на лагерь...</b>\n\nПока вы отдыхаете, вы лучше узнаете друг друга.\n\n👤 <b>Твой напарник:</b>\n🌟 Требование к напарнику: {u2.mayak}\n🚩 Рэд флаги: {flags2}"
                text2 = f"🌙 <b>Ночь спускается на лагерь...</b>\n\nПока вы отдыхаете, вы лучше узнаете друг друга.\n\n👤 <b>Твой напарник:</b>\n🌟 Требование к напарнику: {u1.mayak}\n🚩 Рэд флаги: {flags1}"

                try:
                    await bot.send_message(ds.player1_tg_id, text1)
                except Exception:
                    pass
                try:
                    await bot.send_message(ds.player2_tg_id, text2)
                except Exception:
                    pass

        ds.current_phase += 1
        ds.current_question = 0
        ds.last_activity = datetime.datetime.utcnow()

        if ds.current_phase > 3:
            ds.status = "finished"
            s.commit()
            await finish_dungeon(ds_id)
            return
        s.commit()
    await send_dungeon_question(ds_id)


async def finish_dungeon(ds_id: int):
    try:
        with SessionLocal() as s:
            ds = s.get(DungeonSession, ds_id)
            if not ds:
                return

            total = ds.phase1_matches + ds.phase2_matches + ds.phase3_matches
            ratio = total / 11

            if ratio >= 0.75:
                verdict, desc, reward = "💖 Идеальный резонанс", "Вы совпали почти во всём.", 100
            elif ratio >= 0.5:
                verdict, desc, reward = "✨ Хорошая совместимость", "Вам есть о чём поговорить.", 70
            elif ratio >= 0.25:
                verdict, desc, reward = "🤔 Есть над чем подумать", "Совпадений немного, но они есть.", 40
            else:
                verdict, desc, reward = "💔 Слабый резонанс", "Вы слишком разные.", 20

            u1 = s.query(User).filter_by(tg_id=ds.player1_tg_id).first()
            u2 = s.query(User).filter_by(tg_id=ds.player2_tg_id).first()

            if u1:
                u1.experience += reward
                u1.full_dungeons += 1
                u1.status = "idle"
                u1.partner_tg_id = None
            if u2:
                u2.experience += reward
                u2.full_dungeons += 1
                u2.status = "idle"
                u2.partner_tg_id = None

            s.commit()
            p1_id = ds.player1_tg_id
            p2_id = ds.player2_tg_id

        text = f"🏁 <b>Финал рейда</b>\n\n{verdict}\n{desc}\n\nСовпадений: {total}/11\n✨ +{reward} опыта"

        try:
            await bot.send_message(p1_id, text, reply_markup=kb_after_dungeon())
        except Exception as e:
            logging.error(f"Ошибка отправки финала p1: {e}")

        try:
            await bot.send_message(p2_id, text, reply_markup=kb_after_dungeon())
        except Exception as e:
            logging.error(f"Ошибка отправки финала p2: {e}")

    except Exception as e:
        logging.error(f"КРИТИЧЕСКАЯ ОШИБКА В FINISH_DUNGEON: {e}", exc_info=True)


async def timeout_worker():
    while True:
        try:
            await asyncio.sleep(60)
            cutoff = datetime.datetime.utcnow() - datetime.timedelta(seconds=TURN_TIMEOUT_SECONDS)
            with SessionLocal() as s:
                stale = s.query(DungeonSession).filter(
                    DungeonSession.status == "active",
                    DungeonSession.last_activity < cutoff
                ).all()
                for ds in stale:
                    ds.status = "finished"
                    for tg in (ds.player1_tg_id, ds.player2_tg_id):
                        u = s.query(User).filter_by(tg_id=tg).first()
                        if u:
                            u.status = "idle"
                            u.partner_tg_id = None
                    s.commit()
                    for tg in (ds.player1_tg_id, ds.player2_tg_id):
                        try:
                            await bot.send_message(tg, "⌛ Рейд прерван: слишком долго не было активности.", reply_markup=kb_main())
                        except Exception:
                            pass
        except Exception as e:
            logging.error(f"timeout_worker: {e}")