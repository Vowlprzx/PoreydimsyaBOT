# -*- coding: utf-8 -*-
import asyncio
import logging
import random
import difflib

from core import bot, match_lock, sent_questions
from database import SessionLocal, User, UserTag, DungeonSession
from content.dungeons import DUNGEONS
from content.cities import standardize_city
from content.class_images import CLASS_IMAGES
from utils.helpers import calculate_level
from utils.keyboards import kb_cancel_search, kb_main
from services.users import get_user, save_user
from services.dungeon import send_dungeon_question


async def update_search_msg(chat_id, msg_id, text, markup):
    try:
        await bot.edit_message_text(text, chat_id=chat_id, message_id=msg_id, reply_markup=markup)
    except Exception:
        pass


async def find_partner(tg_id: int, mode: str, with_tags: bool):
    with SessionLocal() as s:
        u = s.query(User).filter_by(tg_id=tg_id).first()
        if not u:
            return None

        my_tags = {t.tag for t in s.query(UserTag).filter_by(user_id=tg_id).all()}

        query = s.query(User).filter(
            User.tg_id != tg_id,
            User.status.in_(["idle", "searching"]),
            User.consent_given == True
        )

        if mode == "strict":
            query = query.filter(User.age.between(u.age - 2, u.age + 2))

        candidates = query.all()
        target_city = standardize_city(u.city)

        for c in candidates:
            c_city = standardize_city(c.city)

            if mode in ["strict", "city"]:
                if c_city != target_city:
                    similarity = difflib.SequenceMatcher(None, target_city, c_city).ratio()
                    if similarity < 0.75:
                        continue

            if with_tags:
                c_tags = {t.tag for t in s.query(UserTag).filter_by(user_id=c.tg_id).all()}
                if not (my_tags & c_tags):
                    continue

            return c
    return None


async def search_process(tg_id: int, chat_id: int, msg_id: int):
    try:
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try:
                await bot.delete_message(chat_id, msg_id)
            except Exception:
                pass
            return
        partner = await find_partner(tg_id, "strict", True)
        if partner:
            return await start_dungeon_with(u, partner, chat_id, msg_id)

        await update_search_msg(chat_id, msg_id, "?? <b>Ищем напарника...</b>\n\nРасширяем поиск (город, возраст). Ждём ещё 10 секунд...", kb_cancel_search())
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try:
                await bot.delete_message(chat_id, msg_id)
            except Exception:
                pass
            return
        partner = await find_partner(tg_id, "strict", False)
        if partner:
            return await start_dungeon_with(u, partner, chat_id, msg_id)

        await update_search_msg(chat_id, msg_id, "?? <b>Ищем напарника...</b>\n\nРасширяем поиск (только город). Ждём ещё 10 секунд...", kb_cancel_search())
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try:
                await bot.delete_message(chat_id, msg_id)
            except Exception:
                pass
            return
        partner = await find_partner(tg_id, "city", False)
        if partner:
            return await start_dungeon_with(u, partner, chat_id, msg_id)

        await update_search_msg(chat_id, msg_id, "?? <b>Ищем напарника...</b>\n\nИщем по всей базе. Последняя попытка...", kb_cancel_search())
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try:
                await bot.delete_message(chat_id, msg_id)
            except Exception:
                pass
            return
        partner = await find_partner(tg_id, "any", False)
        if partner:
            return await start_dungeon_with(u, partner, chat_id, msg_id)

        u = get_user(tg_id)
        if u and u.status == "searching":
            u.status = "idle"
            save_user(u)
            await update_search_msg(chat_id, msg_id, "?? Пока никого не нашли. Попробуй позже — база растёт!", kb_main())

    except Exception as e:
        logging.error(f"Ошибка в поиске: {e}")
        u = get_user(tg_id)
        if u and u.status == "searching":
            u.status = "idle"
            save_user(u)
            await update_search_msg(chat_id, msg_id, f"? Ошибка поиска: {e}", kb_main())


async def start_dungeon_with(u: User, partner: User, chat_id: int, msg_id: int):
    async with match_lock:
        with SessionLocal() as s:
            p_check = s.query(User).filter_by(tg_id=partner.tg_id).first()
            u_check = s.query(User).filter_by(tg_id=u.tg_id).first()

            if not p_check or p_check.status not in ["idle", "searching"]:
                return
            if not u_check or u_check.status != "searching":
                return

            existing_ds = s.query(DungeonSession).filter(
                DungeonSession.status == "active",
                ((DungeonSession.player1_tg_id == u.tg_id) & (DungeonSession.player2_tg_id == partner.tg_id)) |
                ((DungeonSession.player1_tg_id == partner.tg_id) & (DungeonSession.player2_tg_id == u.tg_id))
            ).first()

            if existing_ds:
                return

            sent_questions.clear()

            theme_key = random.choice(list(DUNGEONS.keys()))
            ds = DungeonSession(
                player1_tg_id=u.tg_id,
                player2_tg_id=partner.tg_id,
                theme_key=theme_key,
                status="active",
            )
            s.add(ds)
            u_check.status = "dungeon"
            p_check.status = "dungeon"
            u_check.partner_tg_id = partner.tg_id
            p_check.partner_tg_id = u.tg_id
            s.commit()
            ds_id = ds.id

            p1_level = calculate_level(u_check.experience)
            p2_level = calculate_level(p_check.experience)

            card_text = (
                f"🎉 <b>Нашли напарника!</b>\n\n"
                f"🎭 <b>{p_check.username}</b>\n"
                f"<b>{p_check.class_name}</b> · Уровень {p2_level}\n"
                f"🌟 Требование: {p_check.mayak}\n\n"
                f"Тема: {DUNGEONS[theme_key]['name']}\n\n"
                f"Начинаем рейд…"
            )

            card_text_for_partner = (
                f"🎉 <b>Нашли напарника!</b>\n\n"
                f"🎭 <b>{u_check.username}</b>\n"
                f"<b>{u_check.class_name}</b> · Уровень {p1_level}\n"
                f"🌟 Требование: {u_check.mayak}\n\n"
                f"Тема: {DUNGEONS[theme_key]['name']}\n\n"
                f"Начинаем рейд…"
            )

            p_clean = p_check.class_name.split(" ", 1)[-1]
            p_gender = p_check.gender if p_check.gender else "male"
            p_img_key = f"{p_clean}_{p_gender}"

            u_clean = u_check.class_name.split(" ", 1)[-1]
            u_gender = u_check.gender if u_check.gender else "male"
            u_img_key = f"{u_clean}_{u_gender}"

            logging.info(f"Поиск арта: для меня '{p_img_key}', для напарника '{u_img_key}'")

        try:
            await update_search_msg(chat_id, msg_id, card_text, None)
        except Exception:
            pass

        try:
            if u_img_key in CLASS_IMAGES:
                await bot.send_photo(partner.tg_id, photo=CLASS_IMAGES[u_img_key], caption=card_text_for_partner)
            else:
                await bot.send_message(partner.tg_id, card_text_for_partner)
        except Exception:
            await bot.send_message(partner.tg_id, card_text_for_partner)

        try:
            if p_img_key in CLASS_IMAGES:
                await bot.send_photo(chat_id, photo=CLASS_IMAGES[p_img_key], caption=card_text)
            else:
                await bot.send_message(chat_id, card_text)
        except Exception:
            await bot.send_message(chat_id, card_text)

        await send_dungeon_question(ds_id)