# -*- coding: utf-8 -*-
"""
БОТ "ПОРЕЙДИМСЯ" - ЧИСТАЯ ВЕРСИЯ
"""
import asyncio
import logging
import random
import datetime
import re
from link_checker import contains_link
import os
import difflib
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

load_dotenv()
TRANSLIT_MAP = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e', 'ж': 'zh',
    'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o',
    'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u', 'ф': 'f', 'х': 'kh', 'ц': 'ts',
    'ч': 'ch', 'ш': 'sh', 'щ': 'shch', 'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya'
}
# ========== СЛОВАРЬ СИНОНИМОВ ГОРОДОВ ==========
# Помогает боту понимать, что "Мск", "Москва" и "Moscow" — это один город.
CITY_ALIASES = {
    # Москва и область
    "мск": "москва", "msk": "москва", "moscow": "москва", "москва": "москва",
    # Санкт-Петербург и область
    "спб": "санкт-петербург", "питер": "санкт-петербург", "piter": "санкт-петербург",
    "spb": "санкт-петербург", "санкт-петербург": "санкт-петербург", "петербург": "санкт-петербург",
    # Новосибирск
    "нск": "новосибирск", "новосиб": "новосибирск", "nsk": "новосибирск", "новосибирск": "новосибирск",
    # Екатеринбург
    "екб": "екатеринбург", "eкб": "екатеринбург", "ёбург": "екатеринбург", "ебург": "екатеринбург",
    "ekb": "екатеринбург", "екатеринбург": "екатеринбург",
    # Казань
    "кзн": "казань", "казань": "казань",
    # Нижний Новгород
    "нн": "нижний новгород", "нижний": "нижний новгород", "нижний новгород": "нижний новгород",
    # Челябинск
    "челяба": "челябинск", "челябинск": "челябинск",
    # Красноярск
    "красноярск": "красноярск", "крск": "красноярск",
    # Самара
    "самара": "самара",
    # Омск
    "омск": "омск",
    # Ростов-на-Дону
    "рнд": "ростов-на-дону", "ростов": "ростов-на-дону", "ростов-на-дону": "ростов-на-дону",
    # Уфа
    "уфа": "уфа",
    # Красноярск (дубль для надежности)
    "красноярск": "красноярск",
    # Воронеж
    "врн": "воронеж", "воронеж": "воронеж",
    # Пермь
    "пермь": "пермь",
    # Волгоград
    "влг": "волгоград", "волгоград": "волгоград",
    # Краснодар
    "крд": "краснодар", "краснодар": "краснодар",
    # Саратов
    "саратов": "саратов",
    # Тюмень
    "тюмень": "тюмень",
    # Хабаровск
    "хбр": "хабаровск", "хабара": "хабаровск", "хабаровск": "хабаровск",
    # Владивосток
    "владик": "владивосток", "владивосток": "владивосток",
    # Иркутск
    "иркутск": "иркутск",
    # Барнаул
    "барна": "барнаул", "барнаул": "барнаул",
    # Кемерово
    "кемерово": "кемерово",
    # Новокузнецк
    "кузня": "новокузнецк", "новокузнецк": "новокузнецк",
    # Томск
    "томск": "томск",
    # Оренбург
    "оренбург": "оренбург",
    # Калининград
    "кёниг": "калининград", "кениг": "калининград", "калининград": "калининград",
    # Сочи
    "сочи": "сочи",
    # Тольятти
    "тольятти": "тольятти",
    # Ижевск
    "ижевск": "ижевск",
    # Брянск
    "брянск": "брянск",
    # Курск
    "курск": "курск",
    # Иваново
    "иваново": "иваново",
    # Магнитогорск
    "магнитка": "магнитогорск", "магнитогорск": "магнитогорск",
    # Тверь
    "тверь": "тверь",
    # Ставрополь
    "ставрополь": "ставрополь",
    # Белгород
    "белгород": "белгород",
    # Архангельск
    "архик": "архангельск", "архангельск": "архангельск",
    # Владимир
    "владимир": "владимир",
    # Курган
    "курган": "курган",
    # Псков
    "пск": "псков", "псков": "псков",
    # Петрозаводск
    "птз": "петрозаводск", "петрик": "петрозаводск", "петрозаводск": "петрозаводск",
    # Череповец
    "череп": "череповец", "череповец": "череповец",
}

def standardize_city(text: str) -> str:
    if not text: return ""
    # Убираем точки, запятые и лишние пробелы (например, "г. Москва" -> "москва")
    clean_text = text.lower().replace(".", "").replace(",", "").strip()
    
    # Убираем приставки "г " (город)
    if clean_text.startswith("г "):
        clean_text = clean_text[2:]
        
    return CITY_ALIASES.get(clean_text, clean_text)


def clean_city(text):
    if not text: return ""
    text = text.lower().strip()
    return "".join(TRANSLIT_MAP.get(c, c) for c in text)

# ========== НАСТРОЙКИ ==========
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    print("? Ошибка: BOT_TOKEN не найден!")
    exit()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///database.db")

BOT_NAME = "Порейдимся"
POLICY_URL = "https://telegra.ph/Telegram-bota-Rejd-Serdec-10-05"
SUPPORT_EMAIL = "igor_borysov@mail.ru"

TURN_TIMEOUT_SECONDS = 300
MAX_PREMIUM_USERS_FIRST_1000 = 1000

logging.basicConfig(level=logging.INFO)

# ========== БОТ ==========
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()
sent_questions = set() 

match_lock = asyncio.Lock()
answer_lock = asyncio.Lock()

# ========== БАЗА ДАННЫХ ==========
if DATABASE_URL.startswith("postgresql"):
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"sslmode": "require"})
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

Base = declarative_base()
SessionLocal = sessionmaker(bind=engine)

# ========== МОДЕЛИ ==========
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    tg_id = Column(BigInteger, unique=True, nullable=False)
    username = Column(String(64), nullable=False)
    tg_username = Column(String(64), nullable=True)
    class_name = Column(String(64), nullable=False)
    level = Column(Integer, default=1)
    experience = Column(Integer, default=0)
    
    age = Column(Integer, nullable=True)
    gender = Column(String(10), nullable=True)  # 'male' или 'female'
    city = Column(String(100), nullable=True)
    mayak = Column(String(200), default="")
    red_flags = Column(String(300), default="")
    
    status = Column(String(20), default="idle")
    partner_tg_id = Column(BigInteger, nullable=True)
    
    full_dungeons = Column(Integer, default=0)
    early_exits = Column(Integer, default=0)
    
    last_daily = Column(DateTime, nullable=True)
    daily_streak = Column(Integer, default=0)
    
    consent_given = Column(Boolean, default=False)
    is_18plus = Column(Boolean, default=False)
    is_pioneer = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    last_active = Column(DateTime, default=datetime.datetime.utcnow)

class UserTag(Base):
    __tablename__ = "user_tags"
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, nullable=False)
    category = Column(String(50), nullable=False)
    tag = Column(String(50), nullable=False)

class DungeonSession(Base):
    __tablename__ = "dungeon_sessions"
    id = Column(Integer, primary_key=True)
    player1_tg_id = Column(BigInteger, nullable=False)
    player2_tg_id = Column(BigInteger, nullable=False)
    
    theme_key = Column(String(30), default="forest")
    current_phase = Column(Integer, default=1)
    current_question = Column(Integer, default=0)
    
    player1_answer = Column(Integer, nullable=True)
    player2_answer = Column(Integer, nullable=True)
    player1_ready = Column(Boolean, default=False)
    player2_ready = Column(Boolean, default=False)
    
    phase1_matches = Column(Integer, default=0)
    phase2_matches = Column(Integer, default=0)
    phase3_matches = Column(Integer, default=0)
    
    msg_stage = Column(Integer, default=0)
    player1_msg = Column(String(100), nullable=True)
    player2_msg = Column(String(100), nullable=True)
    
    flag_early_choice = Column(String(50), nullable=True)
    
    status = Column(String(20), default="active")
    last_activity = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Partnership(Base):
    __tablename__ = "partnerships"
    id = Column(Integer, primary_key=True)
    user1_tg_id = Column(BigInteger, nullable=False)
    user2_tg_id = Column(BigInteger, nullable=False)
    games_count = Column(Integer, default=0)
    last_played_at = Column(DateTime, default=datetime.datetime.utcnow)
    

# ========== УТИЛИТЫ ==========
def calculate_level(exp):
    thresholds = [(1, 0), (2, 100), (3, 300), (4, 600), (5, 1000), (6, 1600), (7, 2400), (8, 3500), (9, 4900), (10, 6700)]
    level = 1
    for lvl, threshold in thresholds:
        if exp >= threshold:
            level = lvl
    return level

def progress_to_next_level(exp):
    thresholds = [(1, 0), (2, 100), (3, 300), (4, 600), (5, 1000), (6, 1600), (7, 2400), (8, 3500), (9, 4900), (10, 6700)]
    current_level = calculate_level(exp)
    if current_level >= 10:
        return (exp, exp)
    current_threshold = 0
    next_threshold = exp
    for lvl, th in thresholds:
        if lvl == current_level:
            current_threshold = th
        if lvl == current_level + 1:
            next_threshold = th
            break
    return (exp - current_threshold, next_threshold - current_threshold)

def progress_bar(current, total, length=8):
    if total <= 0:
        return "?" * length
    filled = int((current / total) * length)
    return "?" * max(0, min(length, filled)) + "?" * (length - max(0, min(length, filled)))

def contains_link(text):
    if not text:
        return False
    patterns = [r"https?://", r"www\.", r"t\.me/", r"@\w+", r"\.(com|ru|net|org|io|me)\b"]
    for pat in patterns:
        if re.search(pat, text, re.IGNORECASE):
            return True
    return False
    
# ========== КЛАССЫ ==========
ALL_BASE_CLASSES = ["Рыцарь", "Тёмный Страж", "Варвар", "Волшебник", "Инженер", "Бард", "Тень", "Следопыт", "Жрец", "Друид"]

HYBRIDS = {
    tuple(sorted(["Рыцарь", "Инженер"])): ("?? Рыцарь-механик", "Ты — кузнец своей судьбы. Ты чтишь долг и знаешь, как заставить работать любую систему."),
    tuple(sorted(["Рыцарь", "Жрец"])): ("??? Паладин", "Ты — свет в броне. Честь и вера ведут тебя."),
    tuple(sorted(["Рыцарь", "Варвар"])): ("?? Берсерк", "Ты — ярость в броне."),
    tuple(sorted(["Рыцарь", "Тёмный Страж"])): ("?? Палач", "Ты — судьба предателей."),
    tuple(sorted(["Рыцарь", "Волшебник"])): ("? Магистр", "Ты — клинок и посох."),
    tuple(sorted(["Рыцарь", "Бард"])): ("?? Рыцарь-поэт", "Ты — слово и меч."),
    tuple(sorted(["Рыцарь", "Тень"])): ("?? Ночной страж", "Ты — щит в темноте."),
    tuple(sorted(["Рыцарь", "Следопыт"])): ("?? Рыцарь-разведчик", "Ты — честь на дороге."),
    tuple(sorted(["Рыцарь", "Друид"])): ("?? Хранитель рощи", "Ты — долг перед природой."),
    tuple(sorted(["Тёмный Страж", "Варвар"])): ("?? Кровопийца", "Ты — чистая ярость."),
    tuple(sorted(["Тёмный Страж", "Волшебник"])): ("?? Некромант", "Ты — смерть и знание."),
    tuple(sorted(["Тёмный Страж", "Инженер"])): ("?? Инквизитор", "Ты — машина возмездия."),
    tuple(sorted(["Тёмный Страж", "Бард"])): ("?? Искуситель", "Ты — слово и тьма."),
    tuple(sorted(["Тёмный Страж", "Тень"])): ("?? Призрак", "Ты — неуловимый мститель."),
    tuple(sorted(["Тёмный Страж", "Следопыт"])): ("?? Каратель", "Ты — охота на зло."),
    tuple(sorted(["Тёмный Страж", "Жрец"])): ("?? Судья", "Ты — строгость и вера."),
    tuple(sorted(["Тёмный Страж", "Друид"])): ("?? Тёмный друид", "Ты — природа и смерть."),
    tuple(sorted(["Варвар", "Волшебник"])): ("?? Шаман", "Ты — дикая магия."),
    tuple(sorted(["Варвар", "Инженер"])): ("?? Кузнец", "Ты — сила и мастерство."),
    tuple(sorted(["Варвар", "Бард"])): ("?? Скальд", "Ты — слава и ярость."),
    tuple(sorted(["Варвар", "Тень"])): ("??? Дикарь", "Ты — инстинкты."),
    tuple(sorted(["Варвар", "Следопыт"])): ("?? Зверолов", "Ты — охота и сила."),
    tuple(sorted(["Варвар", "Жрец"])): ("?? Кровавый жрец", "Ты — ярость и вера."),
    tuple(sorted(["Варвар", "Друид"])): ("?? Берсерк природы", "Ты — первобытная сила."),
    tuple(sorted(["Волшебник", "Инженер"])): ("?? Артефактор", "Ты — магия и наука."),
    tuple(sorted(["Волшебник", "Бард"])): ("?? Маэстро", "Ты — магия слова."),
    tuple(sorted(["Волшебник", "Тень"])): ("??? Иллюзионист", "Ты — магия скрытности."),
    tuple(sorted(["Волшебник", "Следопыт"])): ("?? Провидец", "Ты — магия пути."),
    tuple(sorted(["Волшебник", "Жрец"])): ("?? Мистик", "Ты — магия и вера."),
    tuple(sorted(["Волшебник", "Друид"])): ("?? Друид-маг", "Ты — природа и знание."),
    tuple(sorted(["Инженер", "Бард"])): ("?? Изобретатель", "Ты — наука и шоу."),
    tuple(sorted(["Инженер", "Тень"])): ("??? Взломщик", "Ты — механика скрытности."),
    tuple(sorted(["Инженер", "Следопыт"])): ("?? Картограф", "Ты — наука пути."),
    tuple(sorted(["Инженер", "Жрец"])): ("?? Алхимик", "Ты — наука и вера."),
    tuple(sorted(["Инженер", "Друид"])): ("?? Садовник", "Ты — природа и техника."),
    tuple(sorted(["Бард", "Тень"])): ("?? Интриган", "Ты — обаяние и хитрость."),
    tuple(sorted(["Бард", "Следопыт"])): ("?? Странник", "Ты — песнь дорог."),
    tuple(sorted(["Бард", "Жрец"])): ("??? Проповедник", "Ты — слово и вера."),
    tuple(sorted(["Бард", "Друид"])): ("?? Лесной бард", "Ты — песнь природы."),
    tuple(sorted(["Тень", "Следопыт"])): ("?? Лазутчик", "Ты — тихий охотник."),
    tuple(sorted(["Тень", "Жрец"])): ("??? Служитель тайн", "Ты — скрытая вера."),
    tuple(sorted(["Тень", "Друид"])): ("?? Ночной друид", "Ты — тайны природы."),
    tuple(sorted(["Следопыт", "Жрец"])): ("??? Пилигрим", "Ты — путь и вера."),
    tuple(sorted(["Следопыт", "Друид"])): ("?? Хранитель леса", "Ты — природа и путь."),
    tuple(sorted(["Жрец", "Друид"])): ("?? Шаман веры", "Ты — природа и вера."),
}

def get_hybrid_class(scores):
    items = sorted(scores.items(), key=lambda x: -x[1])
    top_score = items[0][1]
    top_classes = [c for c, sc in items if sc == top_score]
    
    if len(top_classes) >= 2:
        c1, c2 = top_classes[0], top_classes[1]
        pair = tuple(sorted([c1, c2]))
        if pair in HYBRIDS:
            _name, desc = HYBRIDS[pair]
            return (_name, desc) 
        return (f"?? {c1}-{c2}", f"Ты — смесь {c1} и {c2}. Редкое сочетание.")
        
    top1 = items[0][0]
    top2 = items[1][0]
    pair = tuple(sorted([top1, top2]))
    if pair in HYBRIDS:
        return HYBRIDS[pair]
    return ("?? Загадочный странник", "Ты — тот, кого ещё не описали.")
    # ========== КВИЗ 5x5 ==========
QUIZ = [
    {
        "text": "?? Ты заходишь в переполненную комнату. Что делаешь?",
        "options": [
            ("Сразу иду знакомиться и заявляю о себе", "Бард"),
            ("Встаю в стороне и наблюдаю", "Тень"),
            ("Иду к тому, кто выглядит одиноким", "Жрец"),
            ("Прохожу к центру, веду себя уверенно", "Рыцарь"),
            ("Оцениваю обстановку, выбираю выгодную позицию", "Тёмный Страж"),
        ]
    },
    {
        "text": "??? Ты нашёл старую карту сокровищ. Что сделаешь?",
        "options": [
            ("Сразу отправляюсь на поиски", "Варвар"),
            ("Изучаю карту, проверяю подлинность", "Волшебник"),
            ("Составляю план и черчу маршрут", "Инженер"),
            ("Пытаюсь продать или обменять", "Бард"),
            ("Иду в одиночку, без лишних глаз", "Следопыт"),
        ]
    },
    {
        "text": "?? Друг подвёл тебя. Твоя реакция?",
        "options": [
            ("Прощаю — все ошибаются", "Жрец"),
            ("Разбираюсь, почему так вышло", "Волшебник"),
            ("Обижаюсь, но виду не подаю", "Тень"),
            ("Говорю прямо, требую исправить", "Рыцарь"),
            ("Удаляю из жизни, как сухую ветку", "Друид"),
        ]
    },
    {
        "text": "??? Какой отдых тебе ближе?",
        "options": [
            ("Поход с палаткой и костром", "Следопыт"),
            ("Экстремальные виды спорта, адреналин", "Варвар"),
            ("Вечеринка с друзьями до утра", "Бард"),
            ("Прогулка по городу, изучение нового", "Инженер"),
            ("Уединение вдали от всех", "Друид"),
        ]
    },
    {
        "text": "?? Что ценишь в людях больше всего?",
        "options": [
            ("Честность", "Рыцарь"),
            ("Ум", "Волшебник"),
            ("Доброту", "Жрец"),
            ("Верность", "Тёмный Страж"),
            ("Свободу", "Друид"),
        ]
    },
]

#удалил QUIZ_SCORES = {}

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
            text = f"?? Твой класс: <b>{cls_name}</b>\n\n{cls_desc}\n\nТеперь выбери свои интересы (теги)."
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
        text = f"?? <b>Вопрос {q_idx+1}/{len(QUIZ)}</b>\n\n{q['text']}"
        
        # --- РАНДОМИЗАЦИЯ ---
        options = list(enumerate(q["options"]))
        random.shuffle(options)
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=opt[1][0][:60], callback_data=f"quiz_{q_idx}_{i}")]
            for i, opt in enumerate(options)
        ])
        
        # Сохраняем, под каким индексом сейчас скрывается правильный ответ
        orig_indices = [opt[0] for opt in options]
        await state.update_data(quiz_orig_indices=orig_indices)
        # --------------------
        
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
    
    data = await state.get_data()
    current_q = data.get("current_quiz_q", -1)
    orig_indices = data.get("quiz_orig_indices", [])
    scores = data.get("quiz_scores", {c: 0 for c in ALL_BASE_CLASSES})
    
    # Если память бота сбросилась (например, из-за перезагрузки Bothost)
    if current_q != q_i or opt_i >= len(orig_indices):
        await cb.message.answer("?? Похоже, бот перезагрузился. Давай продолжим квиз!")
        await send_quiz_question(cb, q_i, scores, state)
        return
        
    real_opt_i = orig_indices[opt_i]
    cls = QUIZ[q_i]["options"][real_opt_i][1]
    scores[cls] = scores.get(cls, 0) + 1
    
    await send_quiz_question(cb, q_i + 1, scores, state)

# ========== ТЕГИ ==========
TAG_QUESTIONS = [
    {"category": "Развлечения", "question": "?? Как ты обычно проводишь свободное время?", "tags": ["Видеоигры", "Фильмы", "Книги", "Музыка", "Рисование", "Настольные игры"]},
    {"category": "Активности", "question": "?? Что из этого тебя заряжает энергией?", "tags": ["Спорт", "Походы", "Велоспорт", "Плавание", "Йога", "Танцы"]},
    {"category": "Путешествия", "question": "?? Если бы у тебя был портал в любую точку мира — куда бы ты шагнул?", "tags": ["?? Новое неизведанное", "??? Лес, костёр и звёзды", "??? Тёплый пляж", "??? Горы и тишина", "??? Шумный мегаполис", "?? Дикая природа"]},
    {"category": "Интеллект", "question": "?? Какая тема вызывает у тебя живой интерес?", "tags": ["Наука", "IT/Технологии", "Психология", "История", "Языки", "Философия"]},
    {"category": "Еда", "question": "??? Что из этого ты предпочитаешь?", "tags": ["Кулинария", "Кофе", "Вино", "Фастфуд", "Суши", "ЗОЖ"]},
    {"category": "Личность", "question": "???????? Как бы ты описал себя в компании?", "tags": ["Лидер", "Наблюдатель", "Эмпат", "Домосед", "Тусовщик", "Дипломат"]},
]

# ========== РЭД ФЛАГИ ==========
RED_FLAGS = [
    "?? Курение",
    "?? Алкоголь",
    "?? Компьютерные игры (много)",
    "?? Саморазвитие (фанатичное)",
    "??? Постоянные голосовые",
    "?? Долгие ответы",
    "?? Сверхобщительность",
    "?? Замкнутость",
    "?? Мат",
    "??? Политика",
    "?? Психология",
    "? Религия",
]
MAX_RED_FLAGS = 2

# ========== FSM ==========
class Reg(StatesGroup):
    consent = State()
    nickname = State()
    age = State()
    gender = State()  
    city = State()
    mayak = State()
    tags = State()
    red_flags = State()

class Edit(StatesGroup):
    field = State()

class Exchange(StatesGroup):
    msg = State()

class AdminState(StatesGroup): 
    broadcast = State()


# ========== КЛАВИАТУРЫ ==========
def kb_consent():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="? Согласен(-на)", callback_data="consent_yes")],
        [InlineKeyboardButton(text="?? Политика конфиденциальности", url=POLICY_URL)],
    ])

def kb_main():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="?? Профиль", callback_data="menu_profile"), InlineKeyboardButton(text="?? Найти напарника", callback_data="menu_search")],
        [InlineKeyboardButton(text="?? Ежедневный вход", callback_data="menu_daily")],
        [InlineKeyboardButton(text="? Помощь", callback_data="menu_help")],
    
    ])
def kb_gender():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="?? Парень", callback_data="gender_male")],
        [InlineKeyboardButton(text="?? Девушка", callback_data="gender_female")],
    ])
def kb_cancel_search():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="? Отменить поиск", callback_data="menu_cancel_search")],
    ])
def kb_profile():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="?? Найти напарника", callback_data="menu_search")],
        [InlineKeyboardButton(text="?? Изменить анкету", callback_data="menu_edit")],
        [InlineKeyboardButton(text="?? Удалить меня", callback_data="menu_delete")],
        [InlineKeyboardButton(text="?? Назад", callback_data="menu_back")],
    ])

def kb_edit():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Ник", callback_data="edit_nickname"), InlineKeyboardButton(text="Возраст", callback_data="edit_age")],
        [InlineKeyboardButton(text="Город", callback_data="edit_city"), InlineKeyboardButton(text="Требование", callback_data="edit_mayak")],
        [InlineKeyboardButton(text="Пол", callback_data="edit_gender")],
        [InlineKeyboardButton(text="Теги", callback_data="edit_tags"), InlineKeyboardButton(text="Рэд флаги", callback_data="edit_borders")],
        [InlineKeyboardButton(text="?? Назад", callback_data="menu_profile")],
    ])

def kb_tags(cat_idx: int, tags: list, chosen: set):
    rows = []
    for i, tag in enumerate(tags):
        mark = "? " if i in chosen else ""
        rows.append([InlineKeyboardButton(text=f"{mark}{tag}", callback_data=f"tag_{cat_idx}_{i}")])
    rows.append([InlineKeyboardButton(text="?? Дальше", callback_data=f"tag_ok_{cat_idx}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_red_flags(chosen: set):
    rows = []
    for i, rf in enumerate(RED_FLAGS):
        mark = "? " if i in chosen else ""
        rows.append([InlineKeyboardButton(text=f"{mark}{rf}", callback_data=f"rf_{i}")])
    rows.append([InlineKeyboardButton(text=f"?? Готово ({len(chosen)}/{MAX_RED_FLAGS})", callback_data="rf_ok")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_question(options: list):
    # Перемешиваем индексы вариантов ответа
    indices = list(range(len(options)))
    random.shuffle(indices)
    
    rows = []
    for i in indices:
        opt = options[i]
        # В callback_data передаем ОРИГИНАЛЬНЫЙ индекс i
        rows.append([InlineKeyboardButton(text=opt["text"][:60], callback_data=f"q_{i}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
    
def kb_admin():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="?? Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="?? Сделать рассылку", callback_data="admin_broadcast")],
    ])
    # ========== ХЕЛПЕРЫ БД ==========
def get_user(tg_id: int):
    with SessionLocal() as s:
        return s.query(User).filter_by(tg_id=tg_id).first()

def save_user(u: User):
    with SessionLocal() as s:
        s.merge(u)
        s.commit()

def get_user_tags(tg_id: int):
    with SessionLocal() as s:
        return s.query(UserTag).filter_by(user_id=tg_id).all()

def get_red_flags(u: User):
    if not u.red_flags:
        return []
    return [x for x in u.red_flags.split("|") if x]

def set_red_flags(u: User, items):
    u.red_flags = "|".join(items)
    save_user(u)

def is_user_ready_full(u: User) -> bool:
    # Проверяем, что класс не дефолтный "Странник"
    return bool(u and u.class_name and u.class_name != "?? Странник" and u.age and u.city and u.mayak)

def render_profile(u: User) -> str:
    lvl = calculate_level(u.experience)
    cur, need = progress_to_next_level(u.experience)
    bar = progress_bar(cur, need, 10)
    tags = get_user_tags(u.tg_id)
    tags_str = ", ".join(t.tag for t in tags[:8]) if tags else "—"
    flags = get_red_flags(u)
    flags_str = ", ".join(flags) if flags else "—"
    pioneer = " ?? Первопроходец" if u.is_pioneer else ""
    streak = u.daily_streak or 0
    return (
        f"?? <b>{u.username}</b>{pioneer}\n"
        f"<b>{u.class_name}</b> · Уровень {lvl}\n"
        f"{bar} {cur}/{need}\n\n"
        f"?? Город: {u.city or '—'}\n"
        f"?? Возраст: {u.age or '—'}\n"
        f"?? Требование к напарнику: {u.mayak or '—'}\n"
        f"?? Рэд флаги: {flags_str}\n"
        f"?? Теги: {tags_str}\n\n"
        f"?? Рейдов пройдено: {u.full_dungeons}\n"
        f"?? Стрик: {streak} дней"
    )

# ========== СТАРТ И СОГЛАСИЕ ==========
@dp.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    u = get_user(msg.from_user.id)
    
    if u and u.consent_given:
        # Проверяем, заполнена ли анкета
        if not is_user_ready_full(u):
            if u.class_name == "?? Странник":
                await msg.answer("?? Твоя анкета не завершена. Давай пройдем квиз на класс (5 вопросов)!")
                await send_quiz_question(msg, 0, {c: 0 for c in ALL_BASE_CLASSES}, state)
                return
            elif not u.age:
                await msg.answer("?? Сколько тебе лет? (только число)")
                await state.set_state(Reg.age)
                return
            elif not u.city:
                await msg.answer("??? Из какого ты города?")
                await state.set_state(Reg.city)
                return
            elif not u.mayak:
                await msg.answer("?? <b>Требование к напарнику</b>\nНапиши, кого бы ты хотел найти (до 200 символов).")
                await state.set_state(Reg.mayak)
                return
        
        # Если всё заполнено - показываем профиль
        text = render_profile(u)
        clean_class_name = u.class_name.split(" ", 1)[-1]
        gender_str = u.gender if u.gender else "male"
        img_key = f"{clean_class_name}_{gender_str}"
        
        if img_key in CLASS_IMAGES:
            try:
                await bot.send_photo(chat_id=msg.from_user.id, photo=CLASS_IMAGES[img_key], caption=text, reply_markup=kb_main())
                return
            except Exception:
                pass
        await msg.answer(text, reply_markup=kb_main())
        return
        
    await msg.answer(
        "?? Привет! Это бот <b>«Порейдимся»</b> — знакомства в стиле RPG.\n\n"
        "Прежде чем начать, нужно согласие на обработку персональных данных "
        "(152-ФЗ). Мы храним только то, что ты сам введёшь.\n\n"
        "Продолжая, ты подтверждаешь, что тебе 18+ и ты согласен(-на) с "
        "обработкой данных.",
        reply_markup=kb_consent(),
    )
    await state.set_state(Reg.consent)

# ========== РЕГИСТРАЦИЯ ==========
@dp.message(Reg.nickname)
async def reg_nick(msg: Message, state: FSMContext):
    nick = (msg.text or "").strip()
    if not (2 <= len(nick) <= 20) or contains_link(nick):
        await msg.answer("? Ник должен быть 2–20 символов, без ссылок и @. Попробуй ещё раз.")
        return
    u = get_user(msg.from_user.id)
    u.username = nick
    save_user(u)
    await state.update_data(nickname=nick)
    await msg.answer("Сколько тебе лет? (только число)")
    await state.set_state(Reg.age)

@dp.message(Reg.age)
async def reg_age(msg: Message, state: FSMContext):
    try:
        age = int((msg.text or "").strip())
    except ValueError:
        await msg.answer("? Введи число, например: 22")
        return
    if not (18 <= age <= 99):
        await msg.answer("? Возраст от 18 до 99.")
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
        await msg.answer("? Название города — 2–100 символов, без ссылок.")
        return
        
    u = get_user(msg.from_user.id)
    # СОХРАНЯЕМ ГОРОД В СТАНДАРТИЗИРОВАННОМ ВИДЕ (например, "СПб" -> "санкт-петербург")
    u.city = standardize_city(city) 
    save_user(u)
    
    await msg.answer("?? <b>Требование к напарнику</b>\nНапиши, кого бы ты хотел найти (до 200 символов).")
    await state.set_state(Reg.mayak)

@dp.message(Reg.mayak)
async def reg_mayak(msg: Message, state: FSMContext):
    text = (msg.text or "").strip()[:200]
    if len(text) < 5 or contains_link(text):
        await msg.answer("? Требование — 5–200 символов, без ссылок.")
        return
    u = get_user(msg.from_user.id)
    u.mayak = text
    save_user(u)

    await msg.answer("?? Отлично! Теперь короткий квиз на класс (5 вопросов).")
    await send_quiz_question(msg, 0, {c: 0 for c in ALL_BASE_CLASSES}, state)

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
async def send_tag_question(msg_or_cb, state: FSMContext):
    data = await state.get_data()
    idx = data.get("tag_cat", 0)
    if idx >= len(TAG_QUESTIONS):
        await state.update_data(rf_chosen=[])
        text = "?? <b>Рэд флаги</b>\n\nОтметь до 2 пунктов — с чем точно не готов(-а) мириться в напарнике.\n3-й слот откроется на 5 уровне."
        if isinstance(msg_or_cb, CallbackQuery):
            await msg_or_cb.message.edit_text(text, reply_markup=kb_red_flags(set()))
        else:
            await msg_or_cb.answer(text, reply_markup=kb_red_flags(set()))
        await state.set_state(Reg.red_flags)
        return
        await state.set_state(Reg.tags)
    q = TAG_QUESTIONS[idx]
    text = f"?? <b>Теги · {idx+1}/{len(TAG_QUESTIONS)}</b>\n\n{q['question']}\n\nВыбери 1 тег:"
    kb = kb_tags(idx, q["tags"], set(data.get("tag_chosen", [])))
    if isinstance(msg_or_cb, CallbackQuery):
        await msg_or_cb.message.edit_text(text, reply_markup=kb)
    else:
        await msg_or_cb.answer(text, reply_markup=kb)

@dp.callback_query(F.data.startswith("tag_") & ~F.data.startswith("tag_ok_"))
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


@dp.callback_query(F.data.startswith("tag_ok_"))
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
        # Удаляем старый тег этой категории из базы (чтобы не было дублей)
        s.query(UserTag).filter_by(user_id=cb.from_user.id, category=cat_name).delete()
        # Записываем новый
        for tag_i in chosen:
            s.add(UserTag(user_id=cb.from_user.id, category=cat_name, tag=q["tags"][tag_i]))
        s.commit()
        
    # Если это последняя категория и мы в режиме редактирования
    if cat_idx + 1 >= len(TAG_QUESTIONS) and data.get("is_editing"):
        await state.clear()
        u = get_user(cb.from_user.id)
        await cb.message.edit_text("? Теги обновлены!", reply_markup=kb_main())
        await cb.message.answer(render_profile(u), reply_markup=kb_profile())
        return
        
    # Иначе идем дальше
    await state.update_data(tag_cat=cat_idx + 1, tag_chosen=[])
    await send_tag_question(cb, state)

# ========== РЭД ФЛАГИ ==========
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
        await cb.message.edit_text("? Рэд флаги обновлены!", reply_markup=kb_main())
        return
        
    # Просто вызываем показ профиля (он сам разберется с картинкой)
    await cb_profile(cb)

QUIZ_SCORES = {}

def _uid_from(target) -> int:
    if isinstance(target, CallbackQuery):
        return target.from_user.id
    if target.from_user:
        return target.from_user.id
    return target.chat.id

async def send_quiz_question(target, q_idx: int, scores: dict = None, state: FSMContext = None):
    _uid = _uid_from(target)
    
    if scores is None:
        data = await state.get_data()
        scores = data.get("quiz_scores", {c: 0 for c in ALL_BASE_CLASSES})
    else:
        await state.update_data(quiz_scores=scores)
        
    if q_idx >= len(QUIZ):
        cls_name, cls_desc = get_hybrid_class(scores)
        u = get_user(_uid)
        if u:
            u.class_name = cls_name
            save_user(u)
            text = f"?? Твой класс: <b>{cls_name}</b>\n\n{cls_desc}\n\nТеперь выбери свои интересы (теги)."
            if isinstance(target, CallbackQuery):
                await target.message.edit_text(text)
            else:
                await target.answer(text)
            
            await state.update_data(tag_cat=0, tag_chosen=[], all_tags=[], is_editing=False, quiz_scores=scores)
            await send_tag_question(target, state)
    else:
        q = QUIZ[q_idx]
        text = f"?? <b>Вопрос {q_idx+1}/{len(QUIZ)}</b>\n\n{q['text']}"
        
        options = list(enumerate(q["options"]))
        random.shuffle(options)
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=opt[1][0][:60], callback_data=f"quiz_{q_idx}_{i}")]
            for i, opt in enumerate(options)
        ])
        
        orig_indices = [opt[0] for opt in options]
        # Сохраняем в память бота: текущий вопрос, перемешанные индексы и баллы
        await state.update_data(
            quiz_orig_indices=orig_indices, 
            current_quiz_q=q_idx, 
            quiz_scores=scores
        )
        
        if isinstance(target, CallbackQuery):
            await target.message.edit_text(text, reply_markup=kb)
        else:
            await target.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("quiz_"))
async def cb_quiz(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    _, q_s, opt_s = cb.data.split("_")
    q_i, opt_i = int(q_s), int(opt_s)
    st = QUIZ_SCORES.get(cb.from_user.id)
    
    if not st or st["idx"] != q_i:
        await cb.answer("Устарело, начни заново", show_alert=True)
        return
        
    scores = st["scores"]
    cls = QUIZ[q_i]["options"][opt_i][1]
    scores[cls] = scores.get(cls, 0) + 1
    
    await send_quiz_question(cb, q_i + 1, scores, state) 
  # ========== ХЕЛПЕРЫ БД ==========
def get_user(tg_id: int):
    with SessionLocal() as s:
        return s.query(User).filter_by(tg_id=tg_id).first()

def save_user(u: User):
    with SessionLocal() as s:
        s.merge(u)
        s.commit()

def get_user_tags(tg_id: int):
    with SessionLocal() as s:
        return s.query(UserTag).filter_by(user_id=tg_id).all()

def get_red_flags(u: User):
    if not u.red_flags: return []
    return [x for x in u.red_flags.split("|") if x]

def set_red_flags(u: User, items):
    u.red_flags = "|".join(items)
    save_user(u)

def is_user_ready_full(u: User) -> bool:
    return bool(u and u.class_name and u.class_name != "?? Странник" and u.age and u.city and u.mayak)

def render_profile(u: User) -> str:
    lvl = calculate_level(u.experience)
    cur, need = progress_to_next_level(u.experience)
    bar = progress_bar(cur, need, 10)
    tags = get_user_tags(u.tg_id)
    tags_str = ", ".join(t.tag for t in tags[:8]) if tags else "—"
    flags = get_red_flags(u)
    flags_str = ", ".join(flags) if flags else "—"
    pioneer = " ?? Первопроходец" if u.is_pioneer else ""
    streak = u.daily_streak or 0
    return (
        f"?? <b>{u.username}</b>{pioneer}\n"
        f"<b>{u.class_name}</b> · Уровень {lvl}\n"
        f"{bar} {cur}/{need}\n\n"
        f"?? Город: {u.city or '—'}\n"
        f"? Пол: {'Парень' if u.gender == 'male' else 'Девушка' if u.gender == 'female' else '—'}\n"
        f"?? Возраст: {u.age or '—'}\n"
        f"?? Требование к напарнику: {u.mayak or '—'}\n"
        f"?? Рэд флаги: {flags_str}\n"
        f"?? Теги: {tags_str}\n\n"
        f"?? Рейдов пройдено: {u.full_dungeons}\n"
        f"?? Стрик: {streak} дней"
    )

# ========== СТАРТ И РЕГИСТРАЦИЯ ==========
@dp.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    u = get_user(msg.from_user.id)
    if u and u.consent_given:
        await msg.answer(f"?? С возвращением, <b>{u.username}</b>!\n\n{render_profile(u)}", reply_markup=kb_main())
        return
    await msg.answer("?? Привет! Это бот <b>«Порейдимся»</b> — знакомства в стиле RPG.\n\nПрежде чем начать, нужно согласие на обработку персональных данных (152-ФЗ).", reply_markup=kb_consent())
    await state.set_state(Reg.consent)

@dp.callback_query(F.data == "consent_yes", Reg.consent)
async def cb_consent(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    with SessionLocal() as s:
        u = s.query(User).filter_by(tg_id=cb.from_user.id).first()
        if not u:
            count = s.query(User).count()
            u = User(tg_id=cb.from_user.id, username=cb.from_user.username or f"user_{cb.from_user.id}", class_name="?? Странник", consent_given=True, is_18plus=True, is_pioneer=(count < 1000))
            s.add(u)
        else:
            u.consent_given = True
        s.commit()
    await cb.message.edit_text("? Согласие получено.\n\nКак тебя зовут? Введи ник (2–20 символов).")
    await state.set_state(Reg.nickname)

@dp.message(Reg.nickname)
async def reg_nick(msg: Message, state: FSMContext):
    nick = (msg.text or "").strip()
    if not (2 <= len(nick) <= 20) or contains_link(nick):
        await msg.answer("? Ник должен быть 2–20 символов, без ссылок и @.")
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
        if not (18 <= age <= 99): raise ValueError
    except ValueError:
        await msg.answer(
        "??? Из какого ты города?\n\n"
        "?? <i>Совет: напиши ближайший крупный город. Так бот быстрее найдет тебе напарника.</i>"
    )
        return
    u = get_user(msg.from_user.id)
    u.age = age
    save_user(u)
    await msg.answer("Из какого ты города?")
    await state.set_state(Reg.city)

@dp.message(Reg.city)
async def reg_city(msg: Message, state: FSMContext):
    city = (msg.text or "").strip()[:100]
    if len(city) < 2 or contains_link(city):
        await msg.answer("? Название города — 2–100 символов, без ссылок.")
        return
    u = get_user(msg.from_user.id)
    u.city = city
    save_user(u)
    await msg.answer("?? <b>Требование к напарнику</b>\nНапиши, кого бы ты хотел найти (до 200 символов).")
    await state.set_state(Reg.mayak)

@dp.message(Reg.mayak)
async def reg_mayak(msg: Message, state: FSMContext):
    text = (msg.text or "").strip()[:200]
    if len(text) < 5 or contains_link(text):
        await msg.answer("? Требование — 5–200 символов, без ссылок.")
        return
    u = get_user(msg.from_user.id)
    u.mayak = text
    save_user(u)
    await msg.answer("?? Отлично! Теперь короткий квиз на класс (5 вопросов).")
    await send_quiz_question(msg, 0, {c: 0 for c in ALL_BASE_CLASSES}, state)

# ========== ТЕГИ И КВИЗ ==========
async def send_tag_question(msg_or_cb, state: FSMContext):
    data = await state.get_data()
    idx = data.get("tag_cat", 0)
    if idx >= len(TAG_QUESTIONS):
        await state.update_data(rf_chosen=[])
        text = "?? <b>Рэд флаги</b>\n\nОтметь до 2 пунктов — с чем точно не готов(-а) мириться в напарнике.\n3-й слот откроется на 5 уровне."
        if isinstance(msg_or_cb, CallbackQuery):
            await msg_or_cb.message.edit_text(text, reply_markup=kb_red_flags(set()))
        else:
            await msg_or_cb.answer(text, reply_markup=kb_red_flags(set()))
        await state.set_state(Reg.red_flags)
        return
    
    await state.set_state(Reg.tags)
    q = TAG_QUESTIONS[idx]
    text = f"?? <b>Теги · {idx+1}/{len(TAG_QUESTIONS)}</b>\n\n{q['question']}\n\nВыбери 1 тег:"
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
        await cb.message.edit_text("? Теги обновлены!", reply_markup=kb_main())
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
        await cb.message.edit_text("? Рэд флаги обновлены!", reply_markup=kb_main())
        await cb.message.answer(render_profile(u), reply_markup=kb_profile())
    else:
        # Проверяем наличие картинки
        gender_str = u.gender if u.gender else "male"
        img_key = f"{u.class_name}_{gender_str}"
        
        if img_key in CLASS_IMAGES:
            try:
                await cb.message.delete() # Удаляем сообщение "Регистрация завершена"
                await bot.send_photo(
                    chat_id=cb.from_user.id,
                    photo=CLASS_IMAGES[img_key],
                    caption=f"?? Регистрация завершена! Твой класс: <b>{u.class_name}</b>",
                    reply_markup=kb_main()
                )
                await bot.send_message(cb.from_user.id, render_profile(u), reply_markup=kb_main())
                return
            except Exception as e:
                logging.error(f"Ошибка отправки фото: {e}")
        
        # Если картинки нет (или произошла ошибка) — шлем текст, как раньше
        await cb.message.edit_text("?? Регистрация завершена! Открываю профиль...")
        await bot.send_message(cb.from_user.id, render_profile(u), reply_markup=kb_main())
def _uid_from(target) -> int:
    if isinstance(target, CallbackQuery):
        return target.from_user.id
    if target.from_user:
        return target.from_user.id
    return target.chat.id

async def send_quiz_question(target, q_idx: int, scores: dict = None, state: FSMContext = None):
    _uid = _uid_from(target)
    
    if scores is None:
        data = await state.get_data()
        scores = data.get("quiz_scores", {c: 0 for c in ALL_BASE_CLASSES})
    else:
        await state.update_data(quiz_scores=scores)
        
    if q_idx >= len(QUIZ):
        cls_name, cls_desc = get_hybrid_class(scores)
        u = get_user(_uid)
        if u:
            u.class_name = cls_name
            save_user(u)
            text = f"?? Твой класс: <b>{cls_name}</b>\n\n{cls_desc}\n\nТеперь выбери свои интересы (теги)."
            if isinstance(target, CallbackQuery):
                await target.message.edit_text(text)
            else:
                await target.answer(text)
            
            await state.update_data(tag_cat=0, tag_chosen=[], all_tags=[], is_editing=False, quiz_scores=scores)
            await send_tag_question(target, state)
    else:
        q = QUIZ[q_idx]
        text = f"?? <b>Вопрос {q_idx+1}/{len(QUIZ)}</b>\n\n{q['text']}"
        
        options = list(enumerate(q["options"]))
        random.shuffle(options)
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=opt[1][0][:60], callback_data=f"quiz_{q_idx}_{i}")]
            for i, opt in enumerate(options)
        ])
        
        orig_indices = [opt[0] for opt in options]
        await state.update_data(
            quiz_orig_indices=orig_indices, 
            current_quiz_q=q_idx, 
            quiz_scores=scores
        )
        
        if isinstance(target, CallbackQuery):
            await target.message.edit_text(text, reply_markup=kb)
        else:
            await target.answer(text, reply_markup=kb)

@dp.callback_query(F.data.startswith("quiz_"))
async def cb_quiz(cb: CallbackQuery, state: FSMContext):
    _, q_s, opt_s = cb.data.split("_")
    q_i, opt_i = int(q_s), int(opt_s)
    
    data = await state.get_data()
    current_q = data.get("current_quiz_q", -1)
    
    if current_q != q_i:
        await cb.answer("Устарело, начни заново", show_alert=True)
        return
        
    orig_indices = data.get("quiz_orig_indices", [])
    scores = data.get("quiz_scores", {c: 0 for c in ALL_BASE_CLASSES})
    
    if opt_i >= len(orig_indices):
        await cb.answer("Устарело, начни заново", show_alert=True)
        return
        
    await cb.answer()
    
    real_opt_i = orig_indices[opt_i]
    cls = QUIZ[q_i]["options"][real_opt_i][1]
    scores[cls] = scores.get(cls, 0) + 1
    
    await send_quiz_question(cb, q_i + 1, scores, state)
    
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


async def update_search_msg(chat_id, msg_id, text, markup):
    try:
        await bot.edit_message_text(text, chat_id=chat_id, message_id=msg_id, reply_markup=markup)
    except Exception:
        pass


async def search_process(tg_id: int, chat_id: int, msg_id: int):
    try:
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try: await bot.delete_message(chat_id, msg_id)
            except: pass
            return
        partner = await find_partner(tg_id, "strict", True)
        if partner: return await start_dungeon_with(u, partner, chat_id, msg_id)

        await update_search_msg(chat_id, msg_id, "?? <b>Ищем напарника...</b>\n\nРасширяем поиск (город, возраст). Ждём ещё 10 секунд...", kb_cancel_search())
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try: await bot.delete_message(chat_id, msg_id)
            except: pass
            return
        partner = await find_partner(tg_id, "strict", False)
        if partner: return await start_dungeon_with(u, partner, chat_id, msg_id)

        await update_search_msg(chat_id, msg_id, "?? <b>Ищем напарника...</b>\n\nРасширяем поиск (только город). Ждём ещё 10 секунд...", kb_cancel_search())
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try: await bot.delete_message(chat_id, msg_id)
            except: pass
            return
        partner = await find_partner(tg_id, "city", False)
        if partner: return await start_dungeon_with(u, partner, chat_id, msg_id)

        await update_search_msg(chat_id, msg_id, "?? <b>Ищем напарника...</b>\n\nИщем по всей базе. Последняя попытка...", kb_cancel_search())
        await asyncio.sleep(10)
        u = get_user(tg_id)
        if not u or u.status != "searching":
            try: await bot.delete_message(chat_id, msg_id)
            except: pass
            return
        partner = await find_partner(tg_id, "any", False)
        if partner: return await start_dungeon_with(u, partner, chat_id, msg_id)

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

async def find_partner(tg_id: int, mode: str, with_tags: bool):
    with SessionLocal() as s:
        u = s.query(User).filter_by(tg_id=tg_id).first()
        if not u: return None
        
        my_tags = {t.tag for t in s.query(UserTag).filter_by(user_id=tg_id).all()}
        
        query = s.query(User).filter(
            User.tg_id != tg_id, 
            User.status.in_(["idle", "searching"]), 
            User.consent_given == True
        )
        
        if mode == "strict":
            query = query.filter(User.age.between(u.age - 2, u.age + 2))
            
        candidates = query.all()
        target_city = standardize_city(u.city) # ИСПОЛЬЗУЕМ СТАНДАРТИЗАЦИЮ
        
        for c in candidates:
            c_city = standardize_city(c.city)  # ИСПОЛЬЗУЕМ СТАНДАРТИЗАЦИЮ
            
            if mode in ["strict", "city"]:
                if c_city != target_city:
                    # Нечеткий поиск для опечаток
                    similarity = difflib.SequenceMatcher(None, target_city, c_city).ratio()
                    if similarity < 0.75:
                        continue
                    
            if with_tags:
                c_tags = {t.tag for t in s.query(UserTag).filter_by(user_id=c.tg_id).all()}
                if not (my_tags & c_tags):
                    continue
                    
            return c
    return None
async def start_dungeon_with(u: User, partner: User, chat_id: int, msg_id: int):
    async with match_lock:
        with SessionLocal() as s:
            p_check = s.query(User).filter_by(tg_id=partner.tg_id).first()
            u_check = s.query(User).filter_by(tg_id=u.tg_id).first()

            if not p_check or p_check.status not in ["idle", "searching"]:
                return
            if not u_check or u_check.status != "searching":
                return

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
                f"?? <b>Нашли напарника!</b>\n\n"
                f"?? <b>{p_check.username}</b>\n"
                f"<b>{p_check.class_name}</b> · Уровень {p2_level}\n"
                f"?? Требование: {p_check.mayak}\n\n"
                f"Тема: {DUNGEONS[theme_key]['name']}\n\n"
                f"Начинаем рейд…"
            )
            
            card_text_for_partner = (
                f"?? <b>Нашли напарника!</b>\n\n"
                f"?? <b>{u_check.username}</b>\n"
                f"<b>{u_check.class_name}</b> · Уровень {p1_level}\n"
                f"?? Требование: {u_check.mayak}\n\n"
                f"Тема: {DUNGEONS[theme_key]['name']}\n\n"
                f"Начинаем рейд…"
            )

        try:
            await update_search_msg(chat_id, msg_id, card_text, None)
            await bot.send_message(partner.tg_id, card_text_for_partner)
        except Exception:
            pass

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

async def start_dungeon_with(u: User, partner: User, chat_id: int, msg_id: int):
    async with match_lock:
        with SessionLocal() as s:
            p_check = s.query(User).filter_by(tg_id=partner.tg_id).first()
            u_check = s.query(User).filter_by(tg_id=u.tg_id).first()

            if not p_check or p_check.status not in ["idle", "searching"]:
                return
            if not u_check or u_check.status != "searching":
                return

            # ЗАЩИТА ОТ ДУБЛЕЙ: проверяем, нет ли уже активного данжа между ними
            existing_ds = s.query(DungeonSession).filter(
                DungeonSession.status == "active",
                ((DungeonSession.player1_tg_id == u.tg_id) & (DungeonSession.player2_tg_id == partner.tg_id)) |
                ((DungeonSession.player1_tg_id == partner.tg_id) & (DungeonSession.player2_tg_id == u.tg_id))
            ).first()
            
            if existing_ds:
                return # Если данж уже есть, просто выходим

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
                f"?? <b>Нашли напарника!</b>\n\n"
                f"?? <b>{p_check.username}</b>\n"
                f"<b>{p_check.class_name}</b> · Уровень {p2_level}\n"
                f"?? Требование: {p_check.mayak}\n\n"
                f"Тема: {DUNGEONS[theme_key]['name']}\n\n"
                f"Начинаем рейд…"
            )
            
            card_text_for_partner = (
                f"?? <b>Нашли напарника!</b>\n\n"
                f"?? <b>{u_check.username}</b>\n"
                f"<b>{u_check.class_name}</b> · Уровень {p1_level}\n"
                f"?? Требование: {u_check.mayak}\n\n"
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
        except Exception: pass
        
        try:
            if u_img_key in CLASS_IMAGES:
                await bot.send_photo(partner.tg_id, photo=CLASS_IMAGES[u_img_key], caption=card_text_for_partner)
            else:
                await bot.send_message(partner.tg_id, card_text_for_partner)
        except Exception as e:
            logging.error(f"Ошибка отправки фото напарнику: {e}")
            await bot.send_message(partner.tg_id, card_text_for_partner)
        
        try:
            if p_img_key in CLASS_IMAGES:
                await bot.send_photo(chat_id, photo=CLASS_IMAGES[p_img_key], caption=card_text)
            else:
                await bot.send_message(chat_id, card_text)
        except Exception as e:
            logging.error(f"Ошибка отправки фото мне: {e}")
            await bot.send_message(chat_id, card_text)

        await send_dungeon_question(ds_id)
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
    if ds.current_phase == 1: ds.phase1_matches += match
    elif ds.current_phase == 2: ds.phase2_matches += match
    else: ds.phase3_matches += match
    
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
        try: await bot.send_message(tg, bridge + add_text)
        except Exception: pass
        
    if ds.current_phase == 2 and ds.current_question >= len(phase["questions"]):
        ds.msg_stage = 1
        s.commit()
        for tg in (ds.player1_tg_id, ds.player2_tg_id):
            try: await bot.send_message(tg, "?? Теперь вы можете обменяться одним сообщением. Напиши что-нибудь напарнику (до 100 символов).")
            except Exception: pass
        return
        
    if ds.current_question >= len(phase["questions"]):
        await advance_phase(ds_id, s)
    else:
        await send_dungeon_question(ds_id)

async def advance_phase(ds_id: int, s=None):
    own = s is None
    if own: s = SessionLocal()
    try:
        ds = s.get(DungeonSession, ds_id)
        if not ds or ds.status != "active":
            return

        # --- ПОКАЗ АНКЕТЫ ПОСЛЕ 1 ФАЗЫ ---
        if ds.current_phase == 1:
            u1 = s.query(User).filter_by(tg_id=ds.player1_tg_id).first()
            u2 = s.query(User).filter_by(tg_id=ds.player2_tg_id).first()
            
            if u1 and u2:
                flags1 = ", ".join([x for x in u1.red_flags.split("|") if x]) if u1.red_flags else ""
                flags2 = ", ".join([x for x in u2.red_flags.split("|") if x]) if u2.red_flags else ""
                
                text1 = f"🎭 <b>Ночь спускается на лагерь...</b>\n\nТвой напарник:\n👤 {u2.username or 'Игрок'}\n🎓 {u2.class_name}\n🏙 {u2.city}\n🚩 {flags2}\n\nПора выдвигаться."
                text2 = f"🎭 <b>Ночь спускается на лагерь...</b>\n\nТвой напарник:\n👤 {u1.username or 'Игрок'}\n🎓 {u1.class_name}\n🏙 {u1.city}\n🚩 {flags1}\n\nПора выдвигаться."
                
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="▶️ Дальше", callback_data=f"dung_next_{ds.id}")],
                    [InlineKeyboardButton(text="🏃 Бросить напарника", callback_data=f"dung_drop_{ds.id}")]
                ])
                
                try: await bot.send_message(ds.player1_tg_id, text1, reply_markup=kb)
                except Exception: pass
                try: await bot.send_message(ds.player2_tg_id, text2, reply_markup=kb)
                except Exception: pass
                
                # СТОП! Ждем нажатия кнопки. Выходим из функции, не переключая фазу.
                return 

        # Переводим на следующую фазу
        ds.current_phase += 1
        ds.current_question = 0
        ds.last_activity = datetime.datetime.utcnow()

        # --- ФИНАЛ ДАНЖА (если фазы закончились) ---
        if ds.current_phase > 3:
            ds.status = "finished"
            
            u1 = s.query(User).filter_by(tg_id=ds.player1_tg_id).first()
            u2 = s.query(User).filter_by(tg_id=ds.player2_tg_id).first()
            
            if u1: u1.full_dungeons = (u1.full_dungeons or 0) + 1
            if u2: u2.full_dungeons = (u2.full_dungeons or 0) + 1
                
            final_text = "🎉 <b>Поздравляем! Вы прошли подземелье и выжили!</b>\n\nРейд засчитан. Вы получили опыт. Возвращайтесь в главное меню за новыми приключениями!"
            
            try: await bot.send_message(ds.player1_tg_id, final_text, reply_markup=kb_main())
            except Exception: pass
            try: await bot.send_message(ds.player2_tg_id, final_text, reply_markup=kb_main())
            except Exception: pass
            
            s.commit()
            return 

        s.commit()
        await send_dungeon_question(ds_id)

    except Exception as e:
        logging.error(f"Ошибка в advance_phase: {e}")
    finally:
        if own: 
            s.close()
# ========== ОБМЕН СООБЩЕНИЯМИ ==========


    with SessionLocal() as s:
        ds = s.query(DungeonSession).filter(
            ((DungeonSession.player1_tg_id == msg.from_user.id) | (DungeonSession.player2_tg_id == msg.from_user.id)) &
            (DungeonSession.status == "active")
        ).first()
        
        is_p1 = ds.player1_tg_id == msg.from_user.id
        if is_p1: ds.player1_msg = text
        else: ds.player2_msg = text
        
        ds.last_activity = datetime.datetime.utcnow()
        s.commit()
        
        p1_id = ds.player1_tg_id
        p2_id = ds.player2_tg_id
        p1_msg = ds.player1_msg
        p2_msg = ds.player2_msg
        ds_id = ds.id

    if p1_msg and p2_msg:
        with SessionLocal() as s:
            ds = s.get(DungeonSession, ds_id)
            if ds: 
                ds.msg_stage = 2
                s.commit()
                
        await state.clear()
        
        try: await bot.send_message(p1_id, f"?? Сообщение от напарника:\n\n{p2_msg}")
        except Exception: pass
        try: await bot.send_message(p2_id, f"?? Сообщение от напарника:\n\n{p1_msg}")
        except Exception: pass
        
        await send_dungeon_question(ds_id)
    else:
        await state.set_state(Exchange.msg)
        await msg.answer("? Отправлено! Ждём ответ напарника.")
# ========== ФИНАЛ ==========
async def finish_dungeon(ds_id: int):
    with SessionLocal() as s:
        ds = s.get(DungeonSession, ds_id)
        total = ds.phase1_matches + ds.phase2_matches + ds.phase3_matches
        ratio = total / 11
        
        if ratio >= 0.75: verdict, desc, reward = "?? Идеальный резонанс", "Вы совпали почти во всём.", 100
        elif ratio >= 0.5: verdict, desc, reward = "? Хорошая совместимость", "Вам есть о чём поговорить.", 70
        elif ratio >= 0.25: verdict, desc, reward = "?? Есть над чем подумать", "Совпадений немного, но они есть.", 40
        else: verdict, desc, reward = "?? Слабый резонанс", "Вы слишком разные.", 20
        
        u1 = s.query(User).filter_by(tg_id=ds.player1_tg_id).first()
        u2 = s.query(User).filter_by(tg_id=ds.player2_tg_id).first()
        
        for u in (u1, u2):
            if u:
                u.experience += reward
                u.full_dungeons += 1
                u.status = "idle"
                u.partner_tg_id = None
        s.commit()
        
        p1_id = u1.tg_id
        p2_id = u2.tg_id

    text = f"?? <b>Финал рейда</b>\n\n{verdict}\n{desc}\n\nСовпадений: {total}/11\n? +{reward} опыта"
    
    try: await bot.send_message(p1_id, text, reply_markup=kb_after_dungeon())
    except Exception: pass
    try: await bot.send_message(p2_id, text, reply_markup=kb_after_dungeon())
    except Exception: pass

# ========== ТАЙМАУТ ==========
async def timeout_worker():
    while True:
        try:
            await asyncio.sleep(60)
            cutoff = datetime.datetime.utcnow() - datetime.timedelta(seconds=TURN_TIMEOUT_SECONDS)
            with SessionLocal() as s:
                stale = s.query(DungeonSession).filter(DungeonSession.status == "active", DungeonSession.last_activity < cutoff).all()
                for ds in stale:
                    ds.status = "finished"
                    for tg in (ds.player1_tg_id, ds.player2_tg_id):
                        u = s.query(User).filter_by(tg_id=tg).first()
                        if u:
                            u.status = "idle"
                            u.partner_tg_id = None
                    s.commit()
                    for tg in (ds.player1_tg_id, ds.player2_tg_id):
                        try: await bot.send_message(tg, "? Рейд прерван: слишком долго не было активности.", reply_markup=kb_main())
                        except Exception: pass
        except Exception as e:
            logging.error(f"timeout_worker: {e}")
            
# ========== АДМИН-ПАНЕЛЬ ==========
ADMIN_ID = 8923218710  

@dp.message(Command("admin"))
async def cmd_admin(msg: Message):
    if msg.from_user.id != ADMIN_ID:
        return 
         
    await msg.answer("?? <b>Добро пожаловать в админ-панель!</b>\nВыбери действие:", reply_markup=kb_admin())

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

# ========== ЛОВУШКА ДЛЯ ЛЮБЫХ СООБЩЕНИЙ ==========
@dp.message(F.text | F.photo)
async def catch_all_messages(msg: Message, state: FSMContext):
    # 1. ПРОВЕРЯЕМ, НЕ ИДЕТ ЛИ ОБМЕН СООБЩЕНИЯМИ
    with SessionLocal() as s:
        ds = s.query(DungeonSession).filter(
            ((DungeonSession.player1_tg_id == msg.from_user.id) | (DungeonSession.player2_tg_id == msg.from_user.id)) &
            (DungeonSession.status == "active") &
            (DungeonSession.msg_stage == 1)
        ).first()

        if ds:
            text = (msg.text or "").strip()[:100]
            if len(text) < 3 or text.isdigit():
                await msg.answer("? Пожалуйста, напиши что-нибудь осмысленное (минимум 3 символа).")
                return

            is_p1 = ds.player1_tg_id == msg.from_user.id
            if is_p1: ds.player1_msg = text
            else: ds.player2_msg = text

            ds.last_activity = datetime.datetime.utcnow()
            s.commit()

            p1_id = ds.player1_tg_id
            p2_id = ds.player2_tg_id
            p1_msg = ds.player1_msg
            p2_msg = ds.player2_msg
            ds_id = ds.id

            # Если оба написали - перекидываем в 3-ю фазу
            if p1_msg and p2_msg:
                with SessionLocal() as s2:
                    ds2 = s2.get(DungeonSession, ds_id)
                    if ds2:
                        ds2.msg_stage = 2
                        s2.commit()

                try: await bot.send_message(p1_id, f"?? Сообщение от напарника:\n\n{p2_msg}")
                except Exception: pass
                try: await bot.send_message(p2_id, f"?? Сообщение от напарника:\n\n{p1_msg}")
                except Exception: pass

                await send_dungeon_question(ds_id)
            else:
                await msg.answer("? Отправлено! Ждём ответ напарника.")
            return # Сообщение обработано как часть рейда

    # 2. ЕСЛИ ЭТО НЕ РЕЙД, РАБОТАЕТ ЛОВУШКА
    current_state = await state.get_state()
    if current_state is not None:
        return # Если человек в процессе регистрации - не мешаем

    u = get_user(msg.from_user.id)
    if u and u.consent_given:
        if is_user_ready_full(u):
            await msg.answer("?? Не понимаю тебя. Вот главное меню:", reply_markup=kb_main())
        else:
            await msg.answer("Давай сначала закончим анкету. Нажми /start")
    else:
        await msg.answer("Нажми /start, чтобы начать.")
    
    
# ========== ВЕБ-СЕРВЕР И ЗАПУСК ==========
async def health_check(request):
    return web.Response(text="Bot is alive!")

async def main():
    logging.info("Бот запускается…")
    app = web.Application()
    app.router.add_get('/', health_check)
    runner = web.AppRunner(app)
     #Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    await runner.setup()
    port = int(os.getenv("PORT", 3000))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    logging.info(f"Web server started on port {port}")

    asyncio.create_task(timeout_worker())
    await dp.start_polling(bot)
   

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Бот остановлен")
