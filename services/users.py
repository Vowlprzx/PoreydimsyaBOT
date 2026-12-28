# -*- coding: utf-8 -*-
from database import SessionLocal, User, UserTag
from utils.helpers import calculate_level, progress_to_next_level, progress_bar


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
    return bool(
        u and u.class_name and u.class_name != "🎭 Странник"
        and u.age and u.city and u.mayak
    )


def render_profile(u: User) -> str:
    lvl = calculate_level(u.experience)
    cur, need = progress_to_next_level(u.experience)
    bar = progress_bar(cur, need, 10)
    tags = get_user_tags(u.tg_id)
    tags_str = ", ".join(t.tag for t in tags[:8]) if tags else "—"
    flags = get_red_flags(u)
    flags_str = ", ".join(flags) if flags else "—"
    pioneer = " 🏅 Первопроходец" if u.is_pioneer else ""
    streak = u.daily_streak or 0
    return (
        f"🎭 <b>{u.username}</b>{pioneer}\n"
        f"<b>{u.class_name}</b> · Уровень {lvl}\n"
        f"{bar} {cur}/{need}\n\n"
        f"📍 Город: {u.city or '—'}\n"
        f"⚧ Пол: {'Парень' if u.gender == 'male' else 'Девушка' if u.gender == 'female' else '—'}\n"
        f"🎂 Возраст: {u.age or '—'}\n"
        f"🌟 Требование к напарнику: {u.mayak or '—'}\n"
        f"🚩 Рэд флаги: {flags_str}\n"
        f"🏷 Теги: {tags_str}\n\n"
        f"🎲 Рейдов пройдено: {u.full_dungeons}\n"
        f"🔥 Стрик: {streak} дней"
    )