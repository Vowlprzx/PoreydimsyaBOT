# -*- coding: utf-8 -*-
import datetime
import logging

from aiogram import F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from core import bot, dp
from config import SUPPORT_EMAIL, POLICY_URL
from database import SessionLocal, User, UserTag, DungeonSession
from content.class_images import CLASS_IMAGES
from utils.keyboards import (
    kb_main, kb_profile, kb_edit, kb_red_flags,
)
from utils.link_checker import contains_link
from services.users import (
    get_user, save_user, render_profile,
)
from handlers.registration import send_quiz_question, send_tag_question
from states import Reg, Edit


@dp.callback_query(F.data == "menu_profile")
async def cb_profile(cb: CallbackQuery):
    await cb.answer()
    u = get_user(cb.from_user.id)
    if not u or not u.consent_given:
        await cb.message.edit_text("Сначала /start")
        return

    clean_class_name = u.class_name.split(" ")[-1] if u.class_name else ""
    gender_str = u.gender if u.gender else "male"
    img_key = f"{clean_class_name}_{gender_str}"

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
                reply_markup=kb_profile(),
            )
            return
        except Exception as e:
            logging.error(f"Ошибка фото в профиле: {e}")

    await bot.send_message(cb.from_user.id, text, reply_markup=kb_profile())


@dp.callback_query(F.data == "menu_back")
async def cb_back(cb: CallbackQuery):
    await cb.answer()
    u = get_user(cb.from_user.id)
    if not u or not u.consent_given:
        await cb.message.edit_text("Сначала /start")
        return

    clean_class_name = u.class_name.split(" ")[-1] if u.class_name else ""
    gender_str = u.gender if u.gender else "male"
    img_key = f"{clean_class_name}_{gender_str}"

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
                reply_markup=kb_main(),
            )
            return
        except Exception as e:
            logging.error(f"Ошибка фото в меню: {e}")

    await bot.send_message(cb.from_user.id, text, reply_markup=kb_main())


@dp.callback_query(F.data == "menu_help")
async def cb_help(cb: CallbackQuery):
    await cb.answer()
    try:
        await cb.message.delete()
    except Exception:
        pass
    await cb.message.answer(
        "❓ <b>Помощь</b>\n\n"
        "🔍 Найти напарника — ищем по городу, возрасту ±2 и общим тегам.\n"
        "🎁 Ежедневный вход — получай опыт за стрик.\n"
        "🎭 Профиль — уровень, теги, рэд флаги.\n\n"
        "Команды: /setname /setage /setcity /setkey /settaboo\n"
        "/reset /delete_me /support /privacy",
        reply_markup=kb_main(),
    )


@dp.callback_query(F.data == "menu_daily")
async def cb_daily(cb: CallbackQuery):
    await cb.answer()
    u = get_user(cb.from_user.id)
    if not u:
        return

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
        await cb.message.delete()
    except Exception:
        pass
    await cb.message.answer(
        f"🎁 <b>Ежедневный вход!</b>\n\n"
        f"🔥 Стрик: {u.daily_streak} дней\n"
        f"✨ +{reward} опыта\n\n"
        f"{render_profile(u)}",
        reply_markup=kb_main(),
    )


@dp.message(Command("reset"))
async def cmd_reset(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("🔄 Состояние сброшено. Нажми /start", reply_markup=kb_main())


@dp.callback_query(F.data == "menu_delete")
async def cb_delete(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    with SessionLocal() as s:
        s.query(UserTag).filter_by(user_id=cb.from_user.id).delete()
        s.query(User).filter_by(tg_id=cb.from_user.id).delete()
        s.query(DungeonSession).filter(
            (DungeonSession.player1_tg_id == cb.from_user.id) |
            (DungeonSession.player2_tg_id == cb.from_user.id)
        ).delete(synchronize_session=False)
        s.commit()
    await state.clear()
    try:
        await cb.message.delete()
    except Exception:
        pass
    await cb.message.answer("🗑 Все твои данные удалены. Напиши /start, чтобы начать заново.")


@dp.message(Command("delete_me"))
async def cmd_delete_me(msg: Message, state: FSMContext):
    with SessionLocal() as s:
        s.query(UserTag).filter_by(user_id=msg.from_user.id).delete()
        s.query(User).filter_by(tg_id=msg.from_user.id).delete()
        s.query(DungeonSession).filter(
            (DungeonSession.player1_tg_id == msg.from_user.id) |
            (DungeonSession.player2_tg_id == msg.from_user.id)
        ).delete(synchronize_session=False)
        s.commit()
    await state.clear()
    await msg.answer("🗑 Все твои данные удалены. Напиши /start, чтобы начать заново.")


@dp.message(Command("support"))
async def cmd_support(msg: Message):
    await msg.answer(f"📧 Поддержка: {SUPPORT_EMAIL}")


@dp.message(Command("privacy"))
async def cmd_privacy(msg: Message):
    await msg.answer(f"📄 Политика конфиденциальности:\n{POLICY_URL}")


@dp.callback_query(F.data == "menu_edit")
async def cb_edit(cb: CallbackQuery):
    await cb.answer()
    try:
        await cb.message.delete()
    except Exception:
        pass
    await cb.message.answer("✏️ Что меняем?", reply_markup=kb_edit())


@dp.callback_query(F.data.startswith("edit_"))
async def cb_edit_field(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    field = cb.data.split("_", 1)[1]

    if field == "quiz":
        await state.update_data(is_editing=True)
        try:
            await cb.message.delete()
        except Exception:
            pass
        await cb.message.answer("🎯 Запускаю квиз на класс (5 вопросов).")
        from content.quiz import ALL_BASE_CLASSES
        await send_quiz_question(cb, 0, {c: 0 for c in ALL_BASE_CLASSES}, state)
        return

    if field == "tags":
        await state.update_data(tag_cat=0, tag_chosen=[], all_tags=[], is_editing=True)
        await send_tag_question(cb, state)
        return

    if field == "borders":
        await state.update_data(rf_chosen=[], is_editing=True)
        try:
            await cb.message.delete()
        except Exception:
            pass
        await cb.message.answer(
            "🚩 <b>Рэд флаги</b>\n\nВыбери до 2:",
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
    try:
        await cb.message.delete()
    except Exception:
        pass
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
            await msg.answer("❌ Ник 2–20 символов, без ссылок.")
            return
        u.username = text
    elif field == "age":
        try:
            a = int(text)
            if not (18 <= a <= 99):
                raise ValueError
        except ValueError:
            await msg.answer("❌ Возраст 18–99.")
            return
        u.age = a
    elif field == "city":
        if len(text) < 2 or contains_link(text):
            await msg.answer("❌ Город 2–100 символов.")
            return
        u.city = text
    elif field == "mayak":
        if len(text) < 5 or contains_link(text):
            await msg.answer("❌ Требование 5–200 символов.")
            return
        u.mayak = text

    save_user(u)
    await state.clear()
    await msg.answer("✅ Готово!", reply_markup=kb_main())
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
    await msg.answer("🚩 Рэд флаги (до 2):", reply_markup=kb_red_flags(set()))
    await state.set_state(Reg.red_flags)