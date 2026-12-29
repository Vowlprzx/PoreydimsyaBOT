# -*- coding: utf-8 -*-
import logging

from aiogram import F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext

from core import bot, dp
from database import SessionLocal, User, UserTag
from content.quiz import QUIZ, ALL_BASE_CLASSES, get_hybrid_class
from content.tags import TAG_QUESTIONS, RED_FLAGS, MAX_RED_FLAGS
from content.class_images import CLASS_IMAGES
from utils.keyboards import (
    kb_consent, kb_gender, kb_main, kb_profile, kb_tags, kb_red_flags,
)
from utils.link_checker import contains_link
from services.users import get_user, save_user, set_red_flags, render_profile
from states import Reg

QUIZ_SCORES = {}


@dp.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    u = get_user(msg.from_user.id)
    if u and u.consent_given:
        await msg.answer(
            f"👋 С возвращением, <b>{u.username}</b>!\n\n{render_profile(u)}",
            reply_markup=kb_main(),
        )
        return
    await msg.answer(
        "👋 Привет! Это бот <b>«Порейдимся»</b> — знакомства в стиле RPG.\n\n"
        "Прежде чем начать, нужно согласие на обработку персональных данных "
        "(152-ФЗ). Мы храним только то, что ты сам введёшь.\n\n"
        "Продолжая, ты подтверждаешь, что тебе 18+ и ты согласен(-на) с "
        "обработкой данных.",
        reply_markup=kb_consent(),
    )
    await state.set_state(Reg.consent)


@dp.callback_query(F.data == "consent_yes", Reg.consent)
async def cb_consent(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    with SessionLocal() as s:
        u = s.query(User).filter_by(tg_id=cb.from_user.id).first()
        if not u:
            count = s.query(User).count()
            u = User(
                tg_id=cb.from_user.id,
                username=cb.from_user.username or f"user_{cb.from_user.id}",
                tg_username=cb.from_user.username,
                class_name="🎭 Странник",
                consent_given=True,
                is_18plus=True,
                is_pioneer=(count < 1000),
            )
            s.add(u)
        else:
            u.consent_given = True
        s.commit()
    await cb.message.edit_text("✅ Согласие получено.\n\nКак тебя зовут? Введи ник (2–20 символов).")
    await state.set_state(Reg.nickname)


@dp.message(Reg.nickname)
async def reg_nick(msg: Message, state: FSMContext):
    nick = (msg.text or "").strip()
    if not (2 <= len(nick) <= 20) or contains_link(nick):
        await msg.answer("❌ Ник должен быть 2–20 символов, без ссылок и @. Попробуй ещё раз.")
        return
    u = get_user(msg.from_user.id)
    u.username = nick
    save_user(u)
    await msg.answer("Сколько тебе лет? (только число)")
    await state.set_state(Reg.age)


@dp.message(Reg.age)
async def reg_age(msg: Message, state: FSMContext):
    try:
        age = int((msg.text or "").strip())
    except ValueError:
        await msg.answer("❌ Введи число, например: 22")
        return
    if not (18 <= age <= 99):
        await msg.answer("❌ Возраст от 18 до 99.")
        return
    u = get_user(msg.from_user.id)
    u.age = age
    save_user(u)
    await msg.answer("Укажи свой пол:", reply_markup=kb_gender())
    await state.set_state(Reg.gender)


@dp.callback_query(F.data.startswith("gender_"), Reg.gender)
async def reg_gender(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    gender = cb.data.split("_")[1]
    u = get_user(cb.from_user.id)
    u.gender = gender
    save_user(u)
    await cb.message.edit_text("Из какого ты города?")
    await state.set_state(Reg.city)


@dp.message(Reg.city)
async def reg_city(msg: Message, state: FSMContext):
    city = (msg.text or "").strip()[:100]
    if len(city) < 2 or contains_link(city):
        await msg.answer("❌ Название города — 2–100 символов, без ссылок.")
        return
    u = get_user(msg.from_user.id)
    u.city = city
    save_user(u)
    await msg.answer("🌟 <b>Требование к напарнику</b>\nНапиши, кого бы ты хотел найти (до 200 символов).")
    await state.set_state(Reg.mayak)


@dp.message(Reg.mayak)
async def reg_mayak(msg: Message, state: FSMContext):
    text = (msg.text or "").strip()[:200]
    if len(text) < 5 or contains_link(text):
        await msg.answer("❌ Требование — 5–200 символов, без ссылок.")
        return
    u = get_user(msg.from_user.id)
    u.mayak = text
    save_user(u)
    await msg.answer("🎯 Отлично! Теперь короткий квиз на класс (5 вопросов).")
    await send_quiz_question(msg, 0, {c: 0 for c in ALL_BASE_CLASSES}, state)


def _uid_from(target) -> int:
    if isinstance(target, CallbackQuery):
        return target.from_user.id
    if target.from_user:
        return target.from_user.id
    return target.chat.id


async def send_quiz_question(target, q_idx: int, scores: dict = None, state: FSMContext = None):
    _uid = _uid_from(target)
    if scores is None:
        scores = {c: 0 for c in ALL_BASE_CLASSES}

    if q_idx >= len(QUIZ):
        cls_name, cls_desc = get_hybrid_class(scores)
        u = get_user(_uid)
        if u:
            u.class_name = cls_name
            save_user(u)
            text = f"🎉 Твой класс: <b>{cls_name}</b>\n\n{cls_desc}\n\nТеперь выбери свои интересы (теги)."
            if isinstance(target, CallbackQuery):
                await target.message.edit_text(text)
            else:
                await target.answer(text)
            QUIZ_SCORES.pop(_uid, None)
            await state.update_data(tag_cat=0, tag_chosen=[], all_tags=[], is_editing=False)
            await send_tag_question(target, state)
        else:
            QUIZ_SCORES.pop(_uid, None)
    else:
        q = QUIZ[q_idx]
        text = f"🎯 <b>Вопрос {q_idx+1}/{len(QUIZ)}</b>\n\n{q['text']}"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=opt_text[:60], callback_data=f"quiz_{q_idx}_{i}")]
            for i, (opt_text, cls) in enumerate(q["options"])
        ])
        if isinstance(target, CallbackQuery):
            await target.message.edit_text(text, reply_markup=kb)
        else:
            await target.answer(text, reply_markup=kb)
        QUIZ_SCORES[_uid] = {"idx": q_idx, "scores": scores}


@dp.callback_query(F.data.startswith("quiz_"))
async def cb_quiz(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    _, q_s, opt_s = cb.data.split("_")
    q_i, opt_i = int(q_s), int(opt_s)
    st = QUIZ_SCORES.get(cb.from_user.id)
    if not st or st["idx"] != q_i:
        await cb.answer("Устарело", show_alert=True)
        return
    scores = st["scores"]
    cls = QUIZ[q_i]["options"][opt_i][1]
    scores[cls] = scores.get(cls, 0) + 1
    await send_quiz_question(cb, q_i + 1, scores, state)


async def send_tag_question(msg_or_cb, state: FSMContext):
    data = await state.get_data()
    idx = data.get("tag_cat", 0)
    if idx >= len(TAG_QUESTIONS):
        await state.update_data(rf_chosen=[])
        text = "🚩 <b>Рэд флаги</b>\n\nОтметь до 2 пунктов — с чем точно не готов(-а) мириться в напарнике.\n3-й слот откроется на 5 уровне."
        if isinstance(msg_or_cb, CallbackQuery):
            await msg_or_cb.message.edit_text(text, reply_markup=kb_red_flags(set()))
        else:
            await msg_or_cb.answer(text, reply_markup=kb_red_flags(set()))
        await state.set_state(Reg.red_flags)
        return

    await state.set_state(Reg.tags)
    q = TAG_QUESTIONS[idx]
    text = f"🏷 <b>Теги · {idx+1}/{len(TAG_QUESTIONS)}</b>\n\n{q['question']}\n\nВыбери 1 тег:"
    kb = kb_tags(idx, q["tags"], set(data.get("tag_chosen", [])))
    if isinstance(msg_or_cb, CallbackQuery):
        await msg_or_cb.message.edit_text(text, reply_markup=kb)
    else:
        await msg_or_cb.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("tag_") & ~F.data.startswith("tag_ok_"), Reg.tags)
async def cb_tag_toggle(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    _, cat_s, tag_s = cb.data.split("_")
    cat_i, tag_i = int(cat_s), int(tag_s)
    data = await state.get_data()
    chosen = set(data.get("tag_chosen", []))
    if tag_i in chosen:
        chosen.discard(tag_i)
    else:
        chosen = {tag_i}
    await state.update_data(tag_chosen=list(chosen))
    q = TAG_QUESTIONS[cat_i]
    await cb.message.edit_reply_markup(reply_markup=kb_tags(cat_i, q["tags"], chosen))


@dp.callback_query(F.data.startswith("tag_ok_"), Reg.tags)
async def cb_tag_ok(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    cat_idx = int(cb.data.split("_")[-1])
    data = await state.get_data()
    chosen = data.get("tag_chosen", [])

    if not chosen:
        await cb.answer("Выбери хотя бы 1 тег", show_alert=True)
        return

    q = TAG_QUESTIONS[cat_idx]
    cat_name = q["category"]

    with SessionLocal() as s:
        s.query(UserTag).filter_by(user_id=cb.from_user.id, category=cat_name).delete()
        for tag_i in chosen:
            s.add(UserTag(user_id=cb.from_user.id, category=cat_name, tag=q["tags"][tag_i]))
        s.commit()

    if cat_idx + 1 >= len(TAG_QUESTIONS) and data.get("is_editing"):
        await state.clear()
        u = get_user(cb.from_user.id)
        await cb.message.edit_text("✅ Теги обновлены!", reply_markup=kb_main())
        await cb.message.answer(render_profile(u), reply_markup=kb_profile())
        return

    await state.update_data(tag_cat=cat_idx + 1, tag_chosen=[])
    await send_tag_question(cb, state)


@dp.callback_query(F.data.regexp(r"^rf_\d+$"), Reg.red_flags)
async def cb_rf_toggle(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    i = int(cb.data.split("_")[1])
    data = await state.get_data()
    chosen = set(data.get("rf_chosen", []))
    if i in chosen:
        chosen.discard(i)
    else:
        if len(chosen) >= MAX_RED_FLAGS:
            await cb.answer(f"Максимум {MAX_RED_FLAGS}", show_alert=True)
            return
        chosen.add(i)
    await state.update_data(rf_chosen=list(chosen))
    await cb.message.edit_reply_markup(reply_markup=kb_red_flags(chosen))


@dp.callback_query(F.data == "rf_ok", Reg.red_flags)
async def cb_rf_ok(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    data = await state.get_data()
    chosen = data.get("rf_chosen", [])
    is_editing = data.get("is_editing", False)

    u = get_user(cb.from_user.id)
    set_red_flags(u, [RED_FLAGS[i] for i in chosen])
    await state.clear()

    if is_editing:
        await cb.message.edit_text("✅ Рэд флаги обновлены!", reply_markup=kb_main())
        await cb.message.answer(render_profile(u), reply_markup=kb_profile())
        return

    gender_str = u.gender if u.gender else "male"
    clean_class_name = u.class_name.split(" ", 1)[-1] if u.class_name else ""
    img_key = f"{clean_class_name}_{gender_str}"

    if img_key in CLASS_IMAGES:
        try:
            await cb.message.delete()
            await bot.send_photo(
                chat_id=cb.from_user.id,
                photo=CLASS_IMAGES[img_key],
                caption=f"🎉 Регистрация завершена! Твой класс: <b>{u.class_name}</b>",
                reply_markup=kb_main(),
            )
            await bot.send_message(cb.from_user.id, render_profile(u), reply_markup=kb_main())
            return
        except Exception as e:
            logging.error(f"Ошибка отправки фото: {e}")

    await cb.message.edit_text("🎉 Регистрация завершена! Открываю профиль...")
    await bot.send_message(cb.from_user.id, render_profile(u), reply_markup=kb_main())