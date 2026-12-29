# -*- coding: utf-8 -*-
from aiogram.fsm.state import State, StatesGroup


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