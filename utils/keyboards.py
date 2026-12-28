# -*- coding: utf-8 -*-
import random
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import POLICY_URL
from content.tags import RED_FLAGS, MAX_RED_FLAGS


def kb_consent():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Согласен(-на)", callback_data="consent_yes")],
        [InlineKeyboardButton(text="📄 Политика конфиденциальности", url=POLICY_URL)],
    ])


def kb_main():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎭 Профиль", callback_data="menu_profile"),
         InlineKeyboardButton(text="🔍 Найти напарника", callback_data="menu_search")],
        [InlineKeyboardButton(text="🎁 Ежедневный вход", callback_data="menu_daily")],
        [InlineKeyboardButton(text="❓ Помощь", callback_data="menu_help")],
    ])


def kb_after_dungeon():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎭 Профиль", callback_data="menu_profile")],
        [InlineKeyboardButton(text="🏠 В меню", callback_data="menu_back")],
    ])


def kb_gender():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👦 Парень", callback_data="gender_male")],
        [InlineKeyboardButton(text="👧 Девушка", callback_data="gender_female")],
    ])


def kb_cancel_search():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отменить поиск", callback_data="menu_cancel_search")],
    ])


def kb_profile():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Найти напарника", callback_data="menu_search")],
        [InlineKeyboardButton(text="✏️ Изменить анкету", callback_data="menu_edit")],
        [InlineKeyboardButton(text="🗑 Удалить меня", callback_data="menu_delete")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="menu_back")],
    ])


def kb_edit():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Ник", callback_data="edit_nickname"),
         InlineKeyboardButton(text="Возраст", callback_data="edit_age")],
        [InlineKeyboardButton(text="Город", callback_data="edit_city"),
         InlineKeyboardButton(text="Требование", callback_data="edit_mayak")],
        [InlineKeyboardButton(text="Теги", callback_data="edit_tags"),
         InlineKeyboardButton(text="Рэд флаги", callback_data="edit_borders")],
        [InlineKeyboardButton(text="🎯 Пройти квиз на класс", callback_data="edit_quiz")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="menu_profile")],
    ])


def kb_tags(cat_idx: int, tags: list, chosen: set):
    rows = []
    for i, tag in enumerate(tags):
        mark = "✅ " if i in chosen else ""
        rows.append([InlineKeyboardButton(text=f"{mark}{tag}", callback_data=f"tag_{cat_idx}_{i}")])
    rows.append([InlineKeyboardButton(text="➡️ Дальше", callback_data=f"tag_ok_{cat_idx}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_red_flags(chosen: set):
    rows = []
    for i, rf in enumerate(RED_FLAGS):
        mark = "✅ " if i in chosen else ""
        rows.append([InlineKeyboardButton(text=f"{mark}{rf}", callback_data=f"rf_{i}")])
    rows.append([InlineKeyboardButton(text=f"➡️ Готово ({len(chosen)}/{MAX_RED_FLAGS})", callback_data="rf_ok")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_question(options: list):
    indices = list(range(len(options)))
    random.shuffle(indices)
    rows = []
    for i in indices:
        rows.append([InlineKeyboardButton(text=options[i]["text"][:60], callback_data=f"q_{i}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_admin():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📢 Сделать рассылку", callback_data="admin_broadcast")],
    ])