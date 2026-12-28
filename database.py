# -*- coding: utf-8 -*-
import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Boolean,
    DateTime, BigInteger, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DATABASE_URL

if DATABASE_URL.startswith("postgresql"):
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"sslmode": "require"})
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

Base = declarative_base()
SessionLocal = sessionmaker(bind=engine)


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
    gender = Column(String(10), nullable=True)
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


def init_db():
     #Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)