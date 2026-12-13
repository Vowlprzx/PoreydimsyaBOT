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

CLASS_IMAGES = {
    "Алхимик_female": "AgACAgIAAxkBAAIEUmsCihzfOPQyqU-V1w2MUK3izT6vAALzGmsbLTMYSAwlmHg_n7DkAQADAgADeQADPQQ",
    "Артефактор_female": "AgACAgIAAxkBAAIEVGsCikb6GQ2EpmfvWFkQWOEWxiLpAAL0GmsbLTMYSDVf9BYaTNmRAQADAgADeQADPQQ",
    "Артефактор_male": "AgACAgIAAxkBAAIEVmsCina5URLzMoDFVfDlm9bsT0EQAAL1GmsbLTMYSBdUfhRpaZSmAQADAgADeQADPQQ",
    "Берсерк природы_female": "AgACAgIAAxkBAAIEWGsCiqAzzgVnbz9Qoc4QlT3nxTT8AAL2GmsbLTMYSFhpLGEPoZQHAQADAgADeQADPQQ",
    "Берсерк природы_male": "AgACAgIAAxkBAAIE8msCmDSj-RvxkTY42MWuARMEKkTnAAJeG2sbLTMYSFJKR5zxNqf7AQADAgADeQADPQQ",
    "Вампир_female": "AgACAgIAAxkBAAIEWmsCitiJZVg2HKKPuP2l1m1zKrL8AAL3GmsbLTMYSIW9GwT4i2mAAQADAgADeQADPQQ",
    "Вампир_male": "AgACAgIAAxkBAAIEXGsCivz7XvJAoM65n5g3ar00WrcKAAL4GmsbLTMYSAQ8UXYSUVDYAQADAgADeQADPQQ",
    "Взломщик_female": "AgACAgIAAxkBAAIEXmsCixZbg4l0PmqD3OnKW0t-UfMwAAL5GmsbLTMYSKA7F0TI3epcAQADAgADeQADPQQ",
    "Взломщик_male": "AgACAgIAAxkBAAIEYGsCiy5k07hbb_ci2ravLbf-fBjQAAL6GmsbLTMYSFfkWexAXZ9-AQADAgADeQADPQQ",
    "Герольд чести_female": "AgACAgIAAxkBAAIEYmsCi0WA4ba_Ir-y8cI9jIURw-R_AAL7GmsbLTMYSL0QrQQW47EyAQADAgADeQADPQQ",
    "Герольд чести_male": "AgACAgIAAxkBAAIEZGsCi1thIqsgvsZMgqCpsoQOLWYKAAL8GmsbLTMYSKeiF7eR_yW2AQADAgADeQADPQQ",
    "Дикарь_female": "AgACAgIAAxkBAAIEZmsCi3ZzoqxieVS3XHT97SDbFYkiAAL9GmsbLTMYSPoo8mwBdUjgAQADAgADeQADPQQ",
    "Дикарь_male": "AgACAgIAAxkBAAIEaGsCi4wW3bZJy0uFuRpHXWSsCH1vAAL-GmsbLTMYSM1zh1uFiI2yAQADAgADeQADPQQ",
    "Дух леса_female": "AgACAgIAAxkBAAIEamsCi6A2v0XSF_SesMwlqpVgdn7xAAL_GmsbLTMYSI8wqu_R8ZO_AQADAgADeQADPQQ",
    "Дух леса_male": "AgACAgIAAxkBAAIEbGsCi8lDTQG1fw_SwIxSXrXaInRtAAMbaxstMxhISyhVguDntEABAAMCAAN5AAM9BA",
    "Духовный пастырь_female": "AgACAgIAAxkBAAIEbmsCi9oaN7NpXRMrvyDGnftzjpXNAAIBG2sbLTMYSMDyQcOOUgWuAQADAgADeQADPQQ",
    "Духовный пастырь_male": "AgACAgIAAxkBAAIEcGsCi_ap3PpAuJEQw1NTSwYF7nHrAAICG2sbLTMYSKYnfcoch4jUAQADAgADeQADPQQ",
    "Зверолов_female": "AgACAgIAAxkBAAIEcmsCjBUB6TZ5qkIbAnJJe6yuHztfAAIDG2sbLTMYSGNWxb1PwXT4AQADAgADeQADPQQ",
    "Зверолов_male": "AgACAgIAAxkBAAIEdGsCjCpXarcrAsDCvdUY0x_PRYd7AAIEG2sbLTMYSIpyfTFwk70mAQADAgADeQADPQQ",
    "Изобретатель_female": "AgACAgIAAxkBAAIEdmsCjDf9fR7D44h4-L1DkFdrO84ZAAIFG2sbLTMYSBv0FMjT0wm-AQADAgADeQADPQQ",
    "Изобретатель_male": "AgACAgIAAxkBAAIEeGsCjE9Bal7lvpPVfVyEW9v2-a0KAAIGG2sbLTMYSMj2K2u22YsgAQADAgADeQADPQQ",
    "Иллюзионист_female": "AgACAgIAAxkBAAIEemsCjGRRa2xvLnFTHtZyTlQ9j_DdAAIHG2sbLTMYSFhcMmxhCiXGAQADAgADeQADPQQ",
    "Иллюзионист_male": "AgACAgIAAxkBAAIEfGsCjH0IwhW_yZlWFzPpk5FS8TA9AAIIG2sbLTMYSLYltdszj4TUAQADAgADeQADPQQ",
    "Искуситель_female": "AgACAgIAAxkBAAIEfmsCjOLni0yKVO0_yNZGYdebowJJAAIJG2sbLTMYSG-OsvsE9xoqAQADAgADeQADPQQ",
    "Искуситель_male": "AgACAgIAAxkBAAIEgGsCjPqH5tkEgEA3u0LkCIdobkNnAAIKG2sbLTMYSJOvH4JrX0QkAQADAgADeQADPQQ",
    "Каратель_female": "AgACAgIAAxkBAAIEgmsCjREgZAhxVag2y46GKlRe5rRSAAILG2sbLTMYSEPA3Kj0dBjTAQADAgADeAADPQQ",
    "Каратель_male": "AgACAgIAAxkBAAIEhGsCjS5mozwe4EeP-7Q9gIvk6WdCAAING2sbLTMYSHlgGPq2BsNlAQADAgADeQADPQQ",
    "Картограф_female": "AgACAgIAAxkBAAIEhmsCjV3-dqofeVQRDEbIDSrNBW8VAAIQG2sbLTMYSMlAjw0_X0ELAQADAgADeQADPQQ",
    "Картограф_male": "AgACAgIAAxkBAAIEiGsCjXeMyaeTDHzDHZu7wH8oOOIsAAIRG2sbLTMYSBsAAXT4_9SOUwEAAwIAA3kAAz0E",
    "Кузнец_female": "AgACAgIAAxkBAAIEimsCjYPl_GUiwu9hNWGe-3BCHCvAAAISG2sbLTMYSFS-xiHzNmCwAQADAgADeQADPQQ",
    "Кузнец_male": "AgACAgIAAxkBAAIEjGsCjaHZPEz4tQAB3kZCI9SlDg7_5wACExtrGy0zGEh0OFRzy82hbQEAAwIAA3kAAz0E",
    "Кукловод_female": "AgACAgIAAxkBAAIEjmsCja3SBTu1AfUIhq-9RSFHEkLMAAIUG2sbLTMYSN-IGTZlJG3TAQADAgADeQADPQQ",
    "Кукловод_male": "AgACAgIAAxkBAAIEkGsCjcbM3MEns_hPt1gBQb3yTo1SAAIVG2sbLTMYSF9aqJi0NU5rAQADAgADeQADPQQ",
    "Лазутчик_female": "AgACAgIAAxkBAAIEkmsCjdZACLpFXBBjpIXvz4pj_k04AAIWG2sbLTMYSOtH0onbtkNaAQADAgADeQADPQQ",
    "Лазутчик_male": "AgACAgIAAxkBAAIElGsCjfK9-gTDB3V5XZhaM1_CWNMbAAIXG2sbLTMYSHk3NrW3tH9wAQADAgADeQADPQQ",
    "Лич_female": "AgACAgIAAxkBAAIElmsCjgABQ1NMjssQe1OsnKNPPesL2AACGBtrGy0zGEgJsk1dODmSBwEAAwIAA3kAAz0E",
    "Лич_male": "AgACAgIAAxkBAAIEmGsCjhZEDOIeQj63I7V6wjeu8MMkAAIZG2sbLTMYSMLFlD9tsLcZAQADAgADeQADPQQ",
    "Магистр_female": "AgACAgIAAxkBAAIEmmsCjkP49tZfL7K8Ge1sMRiqnH4EAAIaG2sbLTMYSEdRMJ-pj2RSAQADAgADeQADPQQ",
    "Магистр_male": "AgACAgIAAxkBAAIEnGsCjlzEHLe1dLxV-nM8S7n-ex4cAAIbG2sbLTMYSAv9sWSzncFYAQADAgADeQADPQQ",
    "Маэстро_female": "AgACAgIAAxkBAAIEnmsCjmsIPra09x502zZoxOdB18ZaAAIcG2sbLTMYSCdoxbz8xKa8AQADAgADeAADPQQ",
    "Маэстро_male": "AgACAgIAAxkBAAIEoGsCjoTwLyvfniLh6i91LdRfmAI3AAIdG2sbLTMYSH7L77rIRR_nAQADAgADeAADPQQ",
    "Мистик_female": "AgACAgIAAxkBAAIEomsCjpNtZcz7CETjTQVLZ20FLCkzAAIeG2sbLTMYSPxxSUtxSpX-AQADAgADeQADPQQ",
    "Мистик_male": "AgACAgIAAxkBAAIEpGsCjqc5Vms-__X9nmXFv4NiGRchAAIfG2sbLTMYSNtUqjnnnqcNAQADAgADeAADPQQ",
    "Некромант_female": "AgACAgIAAxkBAAIEpmsCjrlrTEGsajSN99I0qLFc4V27AAIgG2sbLTMYSA6pzOnfg54IAQADAgADeQADPQQ",
    "Некромант_male": "AgACAgIAAxkBAAIEqGsCjtXnHMK7jLZgfzMPNDrJz9iKAAIhG2sbLTMYSJ2eNu1l1-IbAQADAgADeQADPQQ",
    "Ночной страж_female": "AgACAgIAAxkBAAIEqmsCjunewHH9NFiwsrOvZAJlM1lJAAIiG2sbLTMYSBZEcoBbKph9AQADAgADeQADPQQ",
    "Ночной страж_male": "AgACAgIAAxkBAAIErGsCjxnmk8urXPSO_zR9NH4Kvr_PAAIjG2sbLTMYSAUjCqIh7gsPAQADAgADeAADPQQ",
    "Паладин_female": "AgACAgIAAxkBAAIErmsCjykIMfTC06nUVPX013jXG-58AAIkG2sbLTMYSIrl2990Q7kZAQADAgADeQADPQQ",
    "Паладин_male": "AgACAgIAAxkBAAIEsGsCjz-T7_RD1-6Np4ZpJN3dmurYAAIlG2sbLTMYSARjiZOWB4JCAQADAgADeQADPQQ",
    "Палач_female": "AgACAgIAAxkBAAIEsmsCj1bl1zbRbR7gw8kAAfC_4STmyQACJxtrGy0zGEjFxg7mLiE27QEAAwIAA3kAAz0E",
    "Палач_male": "AgACAgIAAxkBAAIEtGsCj3KMj9DTYcWcuPv4aCNcxQIVAAIoG2sbLTMYSJfp51DVskKbAQADAgADeQADPQQ",
    "Пилигрим_female": "AgACAgIAAxkBAAIEtmsCj3_axhIHOOnogssnAzCNps7oAAIpG2sbLTMYSJT9FRfOU9pBAQADAgADeQADPQQ",
    "Пилигрим_male": "AgACAgIAAxkBAAIEuGsCj5XgJ0yNKkDvUF7nDtfwKaLAAAIqG2sbLTMYSB_hR5ilFL76AQADAgADeAADPQQ",
    "Призрак_female": "AgACAgIAAxkBAAIEumsCj6LTYAlFDfbbzQ-p3V96BrhrAAIrG2sbLTMYSBq6W17QRcaCAQADAgADeQADPQQ",
    "Призрак_male": "AgACAgIAAxkBAAIEvGsCj7_GvSOqVX72ZGXwW0HC480_AAIsG2sbLTMYSBt9ly0pjqX-AQADAgADeQADPQQ",
    "Призрачный охотник_female": "AgACAgIAAxkBAAIEvmsCj89Ft2gdsbjSvn8_GI-Z8M7zAAItG2sbLTMYSHlehTa0BxYhAQADAgADeQADPQQ",
    "Призрачный охотник_male": "AgACAgIAAxkBAAIEwGsCj-hSj7LLe0EhJuP6AmCOQEQZAAIuG2sbLTMYSI1f-DwCmokNAQADAgADeQADPQQ",
    "Провидец_female": "AgACAgIAAxkBAAIEwmsCj_p1BKhHPW5k4sTYKy-EyBqIAAIvG2sbLTMYSCw-Qm8ZBpKoAQADAgADeQADPQQ",
    "Провидец_male": "AgACAgIAAxkBAAIExGsCkA7Z5EIAAf3PFwyfxngoBIN8MwACMRtrGy0zGEhPksJ5oAMB5wEAAwIAA3kAAz0E",
    "Проповедник_female": "AgACAgIAAxkBAAIExmsCkBtyrrBZ5MqteLFy69JMc8BsAAIyG2sbLTMYSP5BKgyWdzrkAQADAgADeQADPQQ",
    "Проповедник_male": "AgACAgIAAxkBAAIEyGsCkDGN1RZ-3dDzCle0CNYCwYl1AAIzG2sbLTMYSBGC53jpG3fRAQADAgADeQADPQQ",
    "Рыцарь-механик_female": "AgACAgIAAxkBAAIEymsCkD5ZT0YXA-0w5TMGUMluA4ayAAI0G2sbLTMYSMTzX_SuTZIhAQADAgADeQADPQQ",
    "Рыцарь-механик_male": "AgACAgIAAxkBAAIEzGsCkFho0IhdKBr7eWQZR50EiLm5AAI3G2sbLTMYSH1lze5MSg5-AQADAgADeQADPQQ",
    "Садовник_female": "AgACAgIAAxkBAAIEzmsCkGNON6WKvldQw2WjwzT3IiXhAAI5G2sbLTMYSBDywWcFaESaAQADAgADeQADPQQ",
    "Садовник_male": "AgACAgIAAxkBAAIE0GsCkIBWua3-rvXqRDfyrDB9ox8bAAI6G2sbLTMYSO3tutr4tZMNAQADAgADeQADPQQ",
    "Скальд_female": "AgACAgIAAxkBAAIE0msCkI8uQh4ObkjYVVCUtpIrl9-MAAI7G2sbLTMYSF4KXaCFuhrwAQADAgADeQADPQQ",
    "Скальд_male": "AgACAgIAAxkBAAIE1GsCkKavLEVzsFxRd4UmU1PhZqp5AAI8G2sbLTMYSM4Zt-kexpE1AQADAgADeQADPQQ",
    "Странник_female": "AgACAgIAAxkBAAIE1msCkLgZhDHvbh99nkL2BRQybqVcAAI9G2sbLTMYSLvFyjcTRhJ6AQADAgADeQADPQQ",
    "Странник_male": "AgACAgIAAxkBAAIE2GsCkMtlmxgpqBNgLytyve4AAZd9UQACPhtrGy0zGEjgHPmOnJb0cgEAAwIAA3kAAz0E",
    "Судья_female": "AgACAgIAAxkBAAIE2msCkNkkBY8_K8Y_1SKJkaBeOCC_AAJAG2sbLTMYSHVhBKFJNbBoAQADAgADeQADPQQ",
    "Судья_male": "AgACAgIAAxkBAAIE3GsCkO0dT_PiL9nJvkFHuOg7yMMIAAJBG2sbLTMYSA5C28YOsmTIAQADAgADeQADPQQ",
    "Фанатик_female": "AgACAgIAAxkBAAIE3msCkP-YlN3n6EdllV6e8XH3xPkPAAJCG2sbLTMYSNmrR2YpWfIgAQADAgADeQADPQQ",
    "Фанатик_male": "AgACAgIAAxkBAAIE4GsClp2sYuxHOgc9-y2jH5LAYq2tAAJTG2sbLTMYSApkilXIHBuwAQADAgADeQADPQQ",
    "Хранитель леса_female": "AgACAgIAAxkBAAIE4msClq9Z9ogiqqGbkDT9KIotIPspAAJUG2sbLTMYSIA4nUPsw1UlAQADAgADeQADPQQ",
    "Хранитель леса_male": "AgACAgIAAxkBAAIE5GsClsa7RuAv74klCSKMpMPUYxRaAAJVG2sbLTMYSPwEFpHt3cQ9AQADAgADeQADPQQ",
    "Хранитель тайн_female": "AgACAgIAAxkBAAIE5msCltLjye5VurdTHi5Fuj5v5w5QAAJWG2sbLTMYSAaMv9cyTw9bAQADAgADeQADPQQ",
    "Хранитель тайн_male": "AgACAgIAAxkBAAIE6GsClurXJ-NrG2NFiOZZKPEOfCUzAAJXG2sbLTMYSJFSiPAYJAgtAQADAgADeQADPQQ",
    "Шаман_female": "AgACAgIAAxkBAAIE6msClvd-zysse7jdf4eQHS50ISYnAAJYG2sbLTMYSOBSD-Ds26N3AQADAgADeQADPQQ",
    "Шаман_male": "AgACAgIAAxkBAAIE7GsClxpktWf-E01ESwzFl-OEGlx4AAJZG2sbLTMYSP6necBCTanVAQADAgADeQADPQQ",
    "Элементалист_female": "AgACAgIAAxkBAAIE7msClykDzBVqN9QEZ-GsvPYHVVsmAAJaG2sbLTMYSGxHzZ2iAiwCAQADAgADeQADPQQ",
    "Элементалист_male": "AgACAgIAAxkBAAIE8GsCl0Tfwr1iTPnJTb48CMsCwM_hAAJbG2sbLTMYSNRxhtTRsCxsAQADAgADeQADPQQ",
    "Берсерк_female": "AgACAgIAAxkBAAIE9GsCmS7ckJFGwBCPFhZDrMsGMEYXAAJhG2sbLTMYSBzJtn0bR3eAAQADAgADeQADPQQ",
    "Берсерк_male": "AgACAgIAAxkBAAIE9msCmUTtfGzgK0862PQvjJXY4NlpAAJiG2sbLTMYSO8YAh0BX-hbAQADAgADeQADPQQ",
    "Страж границ_female": "AgACAgIAAxkBAAIE-GsCmo_8v2ciGsIjRtUX0qRLOjAIAAJkG2sbLTMYSPK6zIfmTyUzAQADAgADeQADPQQ",
    "Страж границ_male": "AgACAgIAAxkBAAIE-msCmqm7RVAtBRxqkaHlyCUfX2qAAAJlG2sbLTMYSGhmuGSgGEp_AQADAgADeQADPQQ",
    "Хранитель рощи_female": "AgACAgIAAxkBAAIE_GsCm7B2cxwVn6MFwbMm_GL6IbqfAAJmG2sbLTMYSHemcIF3pem-AQADAgADeQADPQQ",
    "Хранитель рощи_male": "AgACAgIAAxkBAAIE_msCm8pqzZCQwQSHn9bu4BdIqe2iAAJnG2sbLTMYSMgQZOngyQl-AQADAgADeQADPQQ",
    "Инквизитор_female": "AgACAgIAAxkBAAIFAAFrAp6r34OPRmNJixYQ5d5ooeWw8gACbBtrGy0zGEgu8LMT1PYrpgEAAwIAA3kAAz0E",
    "Инквизитор_male": "AgACAgIAAxkBAAIFAmsCnsyqaepFlFeA6dp7T5EDR5ZHAAJtG2sbLTMYSKebc9TgVik-AQADAgADeQADPQQ"
}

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

# ========== ПОДЗЕМЕЛЬЯ ==========
DUNGEONS = {}

DUNGEONS["forest"] = {
    "name": "?? Лес оборотней",
    "phases": [
        {
            "name": "?? Таверна «Мрачные Врата»",
            "intro": "Дорога привела вас к старой таверне на краю леса. Свет в окнах горит тускло, но дверь открыта. Где-то внутри играет лютня. И пахнет дымом.",
            "questions": [
                {
                    "text": "?? Вы входите. За дальним столом сидит охотник. Он смотрит на вас — и улыбается так, будто ждал именно вас.",
                    "options": [
                        {"text": "Подойду и заговорю первым", "soft": False},
                        {"text": "Сяду в стороне и понаблюдаю", "soft": True},
                        {"text": "Спрошу у трактирщика, кто это", "soft": True},
                    ],
                    "bridges": {
                        "same": "Охотник поднимает кружку и кивает вам. Трактирщик молча ставит перед вами две тарелки — будто вы уже были здесь раньше.",
                        "soft": "Свечи догорают. Охотник встаёт и подходит к вашему столу — без приглашения. Садится напротив и молчит.",
                        "mixed": "Трактирщик гасит свет. Охотник остаётся сидеть. Его тень на стене дрожит, хотя огня уже нет.",
                    }
                },
                {
                    "text": "?? Охотник наливает вам. Он говорит о проклятии, что лежит на этом лесу. Говорит тихо — так, чтобы слышали только вы.",
                    "options": [
                        {"text": "Выпью и выслушаю до конца", "soft": True},
                        {"text": "Откажусь от выпивки, но слушаю", "soft": False},
                        {"text": "Задам ему прямой вопрос: «Ты кто такой?»", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он досказывает историю до конца. Последние слова — про женщину, которая исчезла здесь три года назад. Он не говорит, кем она была.",
                        "soft": "Он замолкает и смотрит в окно. За стеклом — лес. И что-то светится между деревьями. Тускло. Ждёт.",
                        "mixed": "Он резко встаёт и идёт к выходу. У двери оборачивается: «Утром пойдём. Не задерживайся». И выходит в темноту.",
                    }
                },
                {
                    "text": "?? Ночь. Вы просыпаетесь от воя. За окном — луна. Охотник стоит и смотрит на неё. Не двигается.",
                    "options": [
                        {"text": "Подойду и спрошу, всё ли в порядке", "soft": True},
                        {"text": "Разбужу напарника", "soft": True},
                        {"text": "Тихо возьму оружие", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он оборачивается. Его глаза в темноте кажутся жёлтыми. Но он просто улыбается: «Пора».",
                        "soft": "Вой стихает так же внезапно, как и начался. Утром вы находите охотника у дверей — с рюкзаком и двумя факелами.",
                        "mixed": "Ночь прошла без сна. Охотник ждёт вас на крыльце. Молча. Он не спрашивает, спали ли вы.",
                    }
                },
            ]
        },
        {
            "name": "?? Мрачная глушь",
            "intro": "Утро. Лес встречает вас тишиной — даже птицы молчат. Охотник идёт впереди. Тропа узкая. Деревья смыкаются над головой.",
            "questions": [
                {
                    "text": "?? Тропа раздваивается. Одна дорога — освещённая, широкая. Вторая — тёмная, но короче. Охотник ждёт вашего решения.",
                    "options": [
                        {"text": "Пойду по светлой — не хочу рисковать", "soft": True},
                        {"text": "Пойду по тёмной — быстрее дойдём", "soft": False},
                        {"text": "Спрошу у охотника, какой путь он выберет", "soft": True},
                    ],
                    "bridges": {
                        "same": "Тропа выводит к ручью. Вода чёрная, но чистая. Охотник набирает её в флягу и молча передаёт вам.",
                        "soft": "Лес расступается. Впереди — поляна. На ней что-то лежит. Охотник ускоряет шаг.",
                        "mixed": "Вы выходите к ручью. Охотник оглядывается: «Кто-то шёл за нами». Вы не слышите шагов, но верите ему.",
                    }
                },
                {
                    "text": "?? Из кустов выходит волк. Раненый. Он не нападает — просто смотрит. Ждёт.",
                    "options": [
                        {"text": "Помогу — вдруг он не опасен", "soft": True},
                        {"text": "Обойду стороной", "soft": True},
                        {"text": "Добью — нельзя оставлять за спиной", "soft": False},
                    ],
                    "bridges": {
                        "same": "Волк уходит в чащу. Охотник смотрит ему вслед и говорит: «Он вернётся». И больше ничего.",
                        "soft": "На снегу остаётся кровавый след. Охотник идёт по нему, не оборачиваясь. Вы — следом.",
                        "mixed": "Тишина. Охотник достаёт нож и режет метку на дереве: «Здесь мы были». Его руки не дрожат.",
                    }
                },
                {
                    "text": "??? Между деревьями — хижина. Старая, но не заброшенная. Из трубы идёт дым. Кто-то был здесь совсем недавно.",
                    "options": [
                        {"text": "Останусь и подожду хозяина", "soft": True},
                        {"text": "Позову напарника — осмотрим вместе", "soft": True},
                        {"text": "Обыщу и уйду", "soft": False},
                    ],
                    "bridges": {
                        "same": "В углу — детская игрушка. Охотник берёт её в руки. Долго молчит. Потом кладёт обратно.",
                        "soft": "На столе — карта. Охотник сворачивает её и убирает в карман. Не объясняет, зачем.",
                        "mixed": "Он бросает спичку в очаг. Огонь вспыхивает — и тут же гаснет. «Идём», — говорит он. И выходит.",
                    }
                },
                {
                    "text": "?? Из темноты выходит старик. Сгорбленный. Он говорит: «Не ходите дальше. Там — смерть».",
                    "options": [
                        {"text": "Поблагодарю и поверну назад", "soft": True},
                        {"text": "Пойду дальше — я не верю ему", "soft": False},
                        {"text": "Спрошу, откуда он знает", "soft": False},
                    ],
                    "bridges": {
                        "same": "Старик смотрит на охотника. Долго. Потом уходит в туман. Охотник не провожает его взглядом.",
                        "soft": "Охотник говорит: «Он врёт. Всегда врёт». Но голос у него дрожит. Впервые за всё время.",
                        "mixed": "Старик хрипит: «Ты привёл их сюда». Охотник молчит. Он не отрицает.",
                    }
                },
            ]
        },
        {
            "name": "?? Жилище оборотня",
            "intro": "Ночь. Луна полная. Вы выходите на поляну. И видите его — охотника. Он стоит в центре. И больше не улыбается.",
            "questions": [
                {
                    "text": "?? Его глаза светятся жёлтым. Он снимает плащ. Под ним — шрамы. Много.",
                    "options": [
                        {"text": "Атакую первым", "soft": False},
                        {"text": "Спрошу, что он хочет", "soft": True},
                        {"text": "Притворюсь, что не заметил", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он опускается на колени. Земля под ним трескается. «Теперь ты знаешь».",
                        "soft": "Он говорит: «Я не трону вас. Мне нужна помощь». Голос — как у человека, который давно не просил.",
                        "mixed": "Он снимает плащ и молчит. Шрамы говорят сами за себя.",
                    }
                },
                {
                    "text": "?? Оборотень говорит: «Я помогу вам. Но вы должны сохранить мою тайну».",
                    "options": [
                        {"text": "Соглашусь — он помог нам", "soft": True},
                        {"text": "Откажусь — нельзя доверять монстру", "soft": False},
                        {"text": "Соглашусь, но решу потом", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он встаёт и идёт вперёд. Деревья расступаются перед ним. Он не боится леса.",
                        "soft": "Он говорит: «Спасибо». Впервые за всё время — искренне. Не как охотник, а как человек.",
                        "mixed": "Он замирает. «Если соврёшь — я найду тебя». Он не угрожает. Он просто говорит правду.",
                    }
                },
                {
                    "text": "?? Оборотень говорит: «Есть способ снять проклятие. Но цветок растёт только в логове того, кто меня проклял. Я не могу идти туда один».",
                    "options": [
                        {"text": "Помогу — он заслужил шанс", "soft": True},
                        {"text": "Откажусь — это слишком опасно", "soft": False},
                        {"text": "Спрошу, что он даст взамен", "soft": False},
                    ],
                    "bridges": {
                        "same": "Вы идёте к логову. Чем ближе, тем темнее лес. Оборотень молчит. Он знает, что там.",
                        "soft": "Он ведёт вас потайной тропой. Через час вы видите вход в пещеру. Из неё тянет холодом.",
                        "mixed": "Он говорит: «Я подожду здесь». Садится на камень. И действительно ждёт — сколько бы это ни заняло.",
                    }
                },
                {
                    "text": "?? Вы вернулись в деревню. Жители собрались на площади. Оборотень стоит рядом. Они не знают, кто он.",
                    "options": [
                        {"text": "Скажу правду — пусть решают", "soft": False},
                        {"text": "Совру, чтобы защитить оборотня", "soft": True},
                        {"text": "Спрошу напарника — пусть решает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Толпа молчит. Оборотень кладёт руку вам на плечо. Разворачивается. И уходит в лес. Навсегда.",
                        "soft": "Староста кивает. Ворота закрываются за вашими спинами. Вы остаётесь вдвоём.",
                        "mixed": "Никто не двигается. Только ветер гонит пыль по площади. И оборотень смотрит на вас — долго. Ждёт.",
                    }
                },
            ]
        },
    ],
    "flag_question": 0,
    "flag_options": ["Помогу — вдруг он не опасен", "Обойду стороной", "Добью — нельзя оставлять за спиной"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Рядом с охотником — волк. Тот самый. Он смотрит на вас. Он помнит."},
        "1": {"target_question": 7, "add_text": "Рядом с охотником — волк. Тот самый. Он не враг, но и не друг."},
        "2": {"target_question": 7, "add_text": "Рядом с охотником — волк. Мёртвыми глазами смотрит на вас. Хотя должен быть мёртв."},
    }
}

DUNGEONS["bay"] = {
    "name": "? Бухта призрачных кораблей",
    "phases": [
        {
            "name": "?? Покинутый берег",
            "intro": "Вы выходите на берег. Туман стоит стеной — такой плотный, что не видно собственных ног. Где-то вдали — силуэты кораблей. Они не двигаются. И не качаются на волнах.",
            "questions": [
                {
                    "text": "??? Волны лениво накатывают на песок. Впереди — берег, уходящий в туман. Справа — тёмная вода. Слева — скалы. Куда идёте?",
                    "options": [
                        {"text": "Пойду вдоль берега — надо осмотреться", "soft": True},
                        {"text": "Сразу пойду к кораблям — нельзя терять время", "soft": False},
                        {"text": "Останусь здесь до рассвета — ночью опасно", "soft": True},
                    ],
                    "bridges": {
                        "same": "Волны выбрасывают на берег обломок мачты. На нём — вырезанное имя. Вы не знаете, чьё оно.",
                        "soft": "Туман сгущается. Между кораблями мелькает огонёк — и гаснет. Кто-то был там.",
                        "mixed": "Из воды выходит фигура. Она не смотрит на вас. Она идёт к кораблям — медленно, будто устала.",
                    }
                },
                {
                    "text": "??? На берегу — старый фонарь. Он горит. Но вокруг ни души. Стекло мутное, огонь дрожит.",
                    "options": [
                        {"text": "Возьму его — свет пригодится", "soft": False},
                        {"text": "Оставлю — кто-то его зажёг, значит, вернётся", "soft": True},
                        {"text": "Затушу — не хочу, чтобы меня заметили", "soft": False},
                    ],
                    "bridges": {
                        "same": "Фонарь гаснет. В темноте остаётся только шум прибоя. И чьё-то дыхание рядом.",
                        "soft": "Из тумана выходят двое. Они молчат. Они ждут. Чего — неизвестно.",
                        "mixed": "Кто-то окликает вас по имени. Голос знакомый. Но вы никого не видите.",
                    }
                },
                {
                    "text": "?? Из тумана выходит старик. Борода седая, глаза пустые. Он говорит: «Не ходите туда. Они забирают всех».",
                    "options": [
                        {"text": "Спрошу, кто «они»", "soft": False},
                        {"text": "Поблагодарю и пойду дальше", "soft": True},
                        {"text": "Предложу ему пойти с нами", "soft": True},
                    ],
                    "bridges": {
                        "same": "Старик показывает на корабли и исчезает. Туман смыкается там, где он стоял.",
                        "soft": "Он даёт вам амулет — тёплый, как живой. И уходит. Не оборачивается.",
                        "mixed": "Он смеётся. «Все так говорят». И растворяется в воздухе.",
                    }
                },
            ]
        },
        {
            "name": "?? Обломки кораблей",
            "intro": "Туман немного расходится. Вы подходите к первому кораблю. Он разбит, но палуба цела. На досках — свежие следы. Кто-то был здесь недавно.",
            "questions": [
                {
                    "text": "? Вы стоите у борта. Палуба скрипит. Следы ведут к люку. Из люка тянет холодом.",
                    "options": [
                        {"text": "Поднимусь на палубу", "soft": False},
                        {"text": "Обойду корабль по кругу", "soft": True},
                        {"text": "Окликну — вдруг кто-то есть", "soft": False},
                    ],
                    "bridges": {
                        "same": "На палубе — карта. На ней отмечен главный корабль. Крестик. Кто-то очень хотел его найти.",
                        "soft": "Следы ведут к люку. Он приоткрыт. Из него тянет холодом. Вы чувствуете — там кто-то есть.",
                        "mixed": "Из трюма доносится пение. Женский голос. Тихий. Он поёт колыбельную.",
                    }
                },
                {
                    "text": "?? В каюте вы нашли судовой журнал. Последняя запись: «Он среди нас». Чернила свежие. Будто писали сегодня.",
                    "options": [
                        {"text": "Прочитаю журнал с начала", "soft": False},
                        {"text": "Закрою и уйду", "soft": True},
                        {"text": "Покажу напарнику — вдвоём решим", "soft": True},
                    ],
                    "bridges": {
                        "same": "Журнал рассыпается в руках. Остаётся одна страница. С именем. Вашим.",
                        "soft": "Свеча догорает. В темноте кто-то шепчет. Вы не разбираете слов — только интонацию.",
                        "mixed": "Дверь каюты закрывается сама. Вы остаётесь вдвоём. Тишина.",
                    }
                },
                {
                    "text": "?? Где-то в трюме звенит колокол. Он звонит сам по себе. Раз. Два. Три.",
                    "options": [
                        {"text": "Спущусь в трюм", "soft": False},
                        {"text": "Останусь на палубе", "soft": True},
                        {"text": "Стукну по палубе — вдруг отзовётся", "soft": False},
                    ],
                    "bridges": {
                        "same": "Колокол стихает. Из трюма выходит человек. Он смотрит на вас. Долго. Не мигает.",
                        "soft": "Звон прекращается. На палубе появляется фигура в мундире. Она не двигается.",
                        "mixed": "Колокол падает. Тишина. Все корабли вокруг — как один. Все смотрят на вас.",
                    }
                },
                {
                    "text": "??? Перед вами — люк. Из него тянет холодом. Слышны странные звуки — будто кто-то перебирает монеты.",
                    "options": [
                        {"text": "Спущусь один", "soft": False},
                        {"text": "Осмотрю люк — может, там что-то есть", "soft": True},
                        {"text": "Обойду стороной — не хочу рисковать", "soft": True},
                    ],
                    "bridges": {
                        "same": "Внизу — коридор. В конце — свет. И голоса. Они говорят о вас.",
                        "soft": "Люк закрыт. Вы идёте дальше. Звуки стихают — не сразу, постепенно.",
                        "mixed": "Что-то тянет вас вниз. Вы не поддаётесь. Но оно не отпускает.",
                    }
                },
            ]
        },
        {
            "name": "?? Корабль адмирала призраков",
            "intro": "Главный корабль стоит на месте. Паруса чёрные. На палубе — фигура в адмиральском мундире. Она не двигается. И не дышит.",
            "questions": [
                {
                    "text": "?? Вы поднимаетесь на борт. Адмирал стоит у штурвала. Он поворачивает голову. Медленно.",
                    "options": [
                        {"text": "Подойду и заговорю", "soft": False},
                        {"text": "Останусь на месте и подожду", "soft": True},
                        {"text": "Достану оружие", "soft": False},
                    ],
                    "bridges": {
                        "same": "Адмирал поднимает голову. Его глаза — как две чёрные дыры. В них ничего нет.",
                        "soft": "Он говорит: «Я ждал вас. Долго ждал». Голос — как скрип дерева.",
                        "mixed": "Палуба наклоняется. Корабль медленно идёт ко дну. Но вы стоите.",
                    }
                },
                {
                    "text": "?? Адмирал говорит: «Отдайте мне одно имя — и я отпущу вас живыми. Любое имя».",
                    "options": [
                        {"text": "Отдам своё имя", "soft": True},
                        {"text": "Откажусь — имя — это я", "soft": False},
                        {"text": "Спрошу, зачем ему имя", "soft": False},
                    ],
                    "bridges": {
                        "same": "Адмирал кивает. «Хорошо». Море вокруг стихает. Волны замирают.",
                        "soft": "Он улыбается. Впервые за сотни лет. «Свободны». Дверь открывается.",
                        "mixed": "Он поднимает руку. Вода вокруг корабля закипает. Пар закрывает небо.",
                    }
                },
                {
                    "text": "?? Корабль тонет. Осталась одна шлюпка. На двоих. Течение сильное.",
                    "options": [
                        {"text": "Уступлю место напарнику", "soft": True},
                        {"text": "Первым прыгну в шлюпку", "soft": False},
                        {"text": "Будем грести по очереди", "soft": True},
                    ],
                    "bridges": {
                        "same": "Шлюпка отходит. Корабль уходит под воду. На его месте — тишина. И туман.",
                        "soft": "Берег близко. Туман расступается. Вы видите песок.",
                        "mixed": "Вода холодная. Вы гребёте молча. Никто не оглядывается.",
                    }
                },
                {
                    "text": "??? Вы выбрались на берег. Позади — ничего. Только туман. Впереди — рассвет.",
                    "options": [
                        {"text": "Присяду на песок — передохнуть", "soft": True},
                        {"text": "Осмотрюсь — куда нас вынесло", "soft": False},
                        {"text": "Поищу пресную воду — запас на дорогу", "soft": False},
                    ],
                    "bridges": {
                        "same": "Солнце встаёт. Море спокойно. Кораблей больше нет. Только тишина.",
                        "soft": "Вы сидите на песке. Рядом — амулет старика. Он тёплый. Как живой.",
                        "mixed": "Рассвет. Волны лижут берег. Каждый думает о своём. И это нормально.",
                    }
                },
            ]
        },
    ],
    "flag_question": 1,
    "flag_options": ["Возьму его — свет пригодится", "Оставлю — кто-то его зажёг, значит, вернётся", "Затушу — не хочу, чтобы меня заметили"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Адмирал смотрит на фонарь в ваших руках. И кивает. Будто ждал именно этого."},
        "1": {"target_question": 7, "add_text": "Адмирал смотрит на пустые руки. И улыбается. Он знал, что вы не возьмёте."},
        "2": {"target_question": 7, "add_text": "Адмирал смотрит на вас. В его глазах — тьма. Вы погасили его свет. Он этого не забудет."},
    }
}

DUNGEONS["desert"] = {
    "name": "??? Пустыня оставленных надежд",
    "phases": [
        {
            "name": "?? Оазис надежды",
            "intro": "Солнце в зените. Вы идёте уже третий день. Губы сухие, фляга пуста. И тут — впереди — зелень. Настоящая. Оазис. Но что-то с ним не так. У источника сидит человек. Он не двигается.",
            "questions": [
                {
                    "text": "?? Пальмы, тень, вода. Но человек у источника не пьёт. Не двигается. Просто смотрит на воду.",
                    "options": [
                        {"text": "Подойду и спрошу, всё ли в порядке", "soft": True},
                        {"text": "Наберу воды и пойду дальше", "soft": False},
                        {"text": "Сяду рядом и подожду, что он скажет", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он поднимает голову. «Вы первые, кто подошёл». Голос хриплый, как песок.",
                        "soft": "Он протягивает вам флягу. В ней — вода. Чистая. Он отдаёт её без слов.",
                        "mixed": "Он встаёт и уходит в пустыню. Не оглядываясь. Вы не успеваете спросить, куда.",
                    }
                },
                {
                    "text": "?? У него есть еда. Но только на одного. Он протягивает вам лепёшку.",
                    "options": [
                        {"text": "Откажусь — он выглядит хуже нас", "soft": True},
                        {"text": "Возьму — нам нужно выжить", "soft": False},
                        {"text": "Разделю на всех", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Дальше — дюны. Там нет ничего. Будьте осторожны». И замолкает.",
                        "soft": "Он рассказывает, что раньше здесь был город. Теперь — только песок. И память.",
                        "mixed": "Он говорит: «Вы ещё вернётесь». Смеётся и кашляет. И уходит в пустыню.",
                    }
                },
                {
                    "text": "?? Он просит: «Возьмите меня с собой. Я не дойду один. Я знаю — вы идёте к храму».",
                    "options": [
                        {"text": "Возьму — не могу бросить", "soft": True},
                        {"text": "Откажу — он замедлит нас", "soft": False},
                        {"text": "Спрошу напарника, что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он идёт рядом. Медленно. Но идёт. И молчит.",
                        "soft": "Он остаётся у оазиса. «Идите. Я догоню». Но вы знаете, что не догонит.",
                        "mixed": "Он смотрит вам вслед. Долго. Потом садится обратно к воде. И больше не смотрит.",
                    }
                },
            ]
        },
        {
            "name": "?? Жестокие дюны",
            "intro": "Оазис остался позади. Впереди — только песок. Бесконечный. И жара. И тишина. Такая, что слышно, как стучит кровь в висках.",
            "questions": [
                {
                    "text": "?? Впереди — караван. Они машут вам. У вас одна фляга. У них — целый обоз.",
                    "options": [
                        {"text": "Подойду — может, у них есть вода", "soft": True},
                        {"text": "Обойду — у них могут быть плохие намерения", "soft": False},
                        {"text": "Подойду, но оружие наготове", "soft": False},
                    ],
                    "bridges": {
                        "same": "Караванщики дают вам воду. Бесплатно. «Здесь так принято». И идут дальше.",
                        "soft": "Они смотрят на вас и молчат. Потом один говорит: «Идите на север. Там храм».",
                        "mixed": "Они уходят. Один оборачивается: «Не ходите к храму. Он забирает всех». И больше не оборачивается.",
                    }
                },
                {
                    "text": "?? В песке лежит человек. Без сознания. У вас осталось полфляги воды.",
                    "options": [
                        {"text": "Отдам ему всю воду", "soft": True},
                        {"text": "Пройду мимо — нам самим не хватит", "soft": False},
                        {"text": "Смочу ему губы и пойду дальше", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он приходит в себя. «Идите к храму. Там — ответы». И снова теряет сознание.",
                        "soft": "Он не просыпается. Вы идёте дальше. Песок заметает следы. И его тоже.",
                        "mixed": "Он бормочет что-то. Вы не разбираете слов. Только одно: «Не ходи».",
                    }
                },
                {
                    "text": "?? На вас ползёт змея. Не ядовита. Но голодна. И очень упорна.",
                    "options": [
                        {"text": "Отдам еду — она тоже хочет жить", "soft": True},
                        {"text": "Прогоню — нам нужнее", "soft": False},
                        {"text": "Убью — она опасна", "soft": False},
                    ],
                    "bridges": {
                        "same": "Змея уползает. В песке остаётся след. Он ведёт к храму.",
                        "soft": "Она хватает еду и исчезает. Вы идёте дальше голодными. Но живыми.",
                        "mixed": "Она сворачивается клубком. Смотрит на вас. Не уходит. Долго.",
                    }
                },
                {
                    "text": "?? Вы нашли колодец. Вода есть. Но дно тёмное. Глубокое. Спуститься можно.",
                    "options": [
                        {"text": "Спущусь первым", "soft": False},
                        {"text": "Пусть он спустится — я подожду", "soft": False},
                        {"text": "Спустимся вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "На дне — монеты. Много. Кто-то бросал их сюда годами. На удачу. Но удачи не случилось.",
                        "soft": "Вода холодная. Вы пьёте впервые за день. На дне — ничего. Только тьма и тишина.",
                        "mixed": "Верёвка обрывается. Вы выбираетесь по стенам — медленно, цепляясь за камни. Колодец остаётся позади.",
                    }
                },
            ]
        },
        {
            "name": "??? Утонувший в песках храм",
            "intro": "Дюны расступаются. Впереди — храм. Он ушёл в песок наполовину. Вход открыт. Из него тянет холодом. И тишиной. Настоящей.",
            "questions": [
                {
                    "text": "??? Вы стоите у входа. Внутри темно. Но не пусто. Вы чувствуете — там кто-то есть.",
                    "options": [
                        {"text": "Войду сразу", "soft": False},
                        {"text": "Обойду храм — может, есть другой вход", "soft": True},
                        {"text": "Сяду и подожду до утра", "soft": True},
                    ],
                    "bridges": {
                        "same": "Внутри — темнота. Факелы горят сами. Как будто ждали вас. Именно вас.",
                        "soft": "Вы находите боковой вход. Он ведёт вниз. Глубже, чем главный. И темнее.",
                        "mixed": "Ночь прошла. Утром храм выглядит иначе. Больше. И старше.",
                    }
                },
                {
                    "text": "?? В главном зале — статуя. Женщина с чашей. Надпись: «Отдай — и получишь».",
                    "options": [
                        {"text": "Брошу монету — на удачу", "soft": True},
                        {"text": "Ничего не буду бросать — это суеверие", "soft": False},
                        {"text": "Спрошу напарника, что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Монета падает на дно. Чаша наполняется водой. Сама. Вы пьёте — вода холодная и чистая. Как в детстве.",
                        "soft": "Статуя поворачивает голову. Медленно. Смотрит на вас. Из чаши поднимается дым.",
                        "mixed": "Из чаши поднимается дым. Он собирается в фигуру. Фигура молчит. Она ждёт.",
                    }
                },
                {
                    "text": "?? Фигура говорит: «Один из вас должен остаться. Иначе храм не отпустит». Стены начинают дрожать.",
                    "options": [
                        {"text": "Останусь я", "soft": True},
                        {"text": "Пусть останется напарник", "soft": False},
                        {"text": "Откажусь — мы уйдём вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Фигура кивает. «Так и будет». Пол трескается. Вы бежите к выходу. Камни падают за спиной.",
                        "soft": "Она улыбается. «Ты выбрал. Теперь иди». Стены рушатся. Вы успеваете.",
                        "mixed": "Она поднимает руку. Храм рушится. Вы выбегаете в последний момент. Вдвоём.",
                    }
                },
                {
                    "text": "?? Вы вышли из храма. Позади — тишина. Впереди — пустыня. И рассвет.",
                    "options": [
                        {"text": "Присяду на песок — передохнуть", "soft": True},
                        {"text": "Осмотрюсь — куда нас вынесло", "soft": False},
                        {"text": "Поищу воду — запас на дорогу", "soft": False},
                    ],
                    "bridges": {
                        "same": "Солнце встаёт. Пески золотые. Вы идёте на восток. Молча.",
                        "soft": "Храм за спиной оседает. На его месте — ровный песок. Будто и не было.",
                        "mixed": "Вы идёте молча. Каждый — своей дорогой. Но рядом. Пока рядом.",
                    }
                },
            ]
        },
    ],
    "flag_question": 2,
    "flag_options": ["Возьму — не могу бросить", "Откажу — он замедлит нас", "Спрошу напарника, что он думает"],
    "flag_effects": {
        "0": {"target_question": 8, "add_text": "Фигура говорит: «Ты несёшь его с собой. Это правильно. Милосердие — редкая роскошь»."},
        "1": {"target_question": 8, "add_text": "Фигура говорит: «Ты бросил его. Я не осуждаю. Здесь каждый выживает сам»."},
        "2": {"target_question": 8, "add_text": "Фигура говорит: «Ты не решил сам. Может, и хорошо. А может — плохо»."},
    }
}

DUNGEONS["jungle"] = {
    "name": "?? Королевские Джунгли",
    "phases": [
        {
            "name": "??? Лагерь экспедиции",
            "intro": "Джунгли расступаются. Впереди — лагерь. Палатки, костры, люди. Двадцать человек. Они не рады вам. Это видно по глазам. Но и не прогоняют. Пока.",
            "questions": [
                {
                    "text": "?? Вы входите в лагерь. Все замолкают. Смотрят. Один — в форме командира — стоит у костра. Ждёт, что вы скажете.",
                    "options": [
                        {"text": "Подойду к командиру и представлюсь", "soft": False},
                        {"text": "Останусь в стороне, понаблюдаю", "soft": True},
                        {"text": "Заговорю с простыми рабочими — узнаю, что тут творится", "soft": True},
                    ],
                    "bridges": {
                        "same": "Командир кивает: «Вы вовремя. Завтра уходим вглубь. Отдохните». Он не спрашивает имён.",
                        "soft": "Рабочие рассказывают: из прошлой группы никто не вернулся. Только один. И он молчит. До сих пор.",
                        "mixed": "Ночью лагерь затихает. Кто-то ходит между палатками. Не спит. Всю ночь.",
                    }
                },
                {
                    "text": "?? Ночью к вам подходит человек. Лица не видно. Он шепчет: «Не ходите с ними. Они знают, что там».",
                    "options": [
                        {"text": "Спрошу, что он имеет в виду", "soft": False},
                        {"text": "Поблагодарю и вернусь в палатку", "soft": True},
                        {"text": "Расскажу командиру", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он смотрит на вас. Долго. Потом уходит в темноту. Вы не слышите шагов.",
                        "soft": "Утром его нет в лагере. Никто не помнит, как он выглядел. И был ли вообще.",
                        "mixed": "Командир молчит. Потом говорит: «Забудь. Готовься к выходу». И отворачивается.",
                    }
                },
                {
                    "text": "?? Утром лагерь собирается в путь. Командир делит отряд на группы по двое. Вас ставят вместе.",
                    "options": [
                        {"text": "Возьму инициативу в свои руки", "soft": False},
                        {"text": "Дам напарнику выбрать маршрут", "soft": True},
                        {"text": "Пойдём рядом, плечо к плечу", "soft": True},
                    ],
                    "bridges": {
                        "same": "Джунгли смыкаются за спиной. Лагерь исчезает из виду за минуту. Будто его и не было.",
                        "soft": "Тропа узкая. Лианы хлещут по лицу. Вы идёте молча. Так проще.",
                        "mixed": "Джунгли шумят. Где-то вдалеке — рёв. Командир говорит: «Не отставать». И ускоряет шаг.",
                    }
                },
            ]
        },
        {
            "name": "?? Непроходимые джунгли",
            "intro": "Час. Два. Три. Джунгли не кончаются. Тропа петляет, возвращается, снова петляет. Воздух влажный, тяжёлый. И тишина. Слишком тишина.",
            "questions": [
                {
                    "text": "?? Тропа обрывается. Впереди — стена лиан. Толстая, как камень. Командир говорит: «Ищите обход».",
                    "options": [
                        {"text": "Буду рубить — так быстрее", "soft": False},
                        {"text": "Пойду искать обход, как сказал командир", "soft": True},
                        {"text": "Осмотрю лианы — может, есть проход", "soft": True},
                    ],
                    "bridges": {
                        "same": "Лианы поддаются. За ними — тропа. Узкая, но чистая. И тихая.",
                        "soft": "Вы находите обход. Он ведёт к ручью. Вода коричневая, но пить можно. Наверное.",
                        "mixed": "Вы рубите лианы. Из глубины доносится рычание. Ближе, чем было. Намного ближе.",
                    }
                },
                {
                    "text": "?? Стая обезьян окружила вас. Одна держит вашу сумку. Унесла, пока вы спали. Смотрит. Ждёт.",
                    "options": [
                        {"text": "Попробую отобрать силой", "soft": False},
                        {"text": "Предложу обмен — еду за сумку", "soft": True},
                        {"text": "Оставлю сумку — жизнь важнее", "soft": True},
                    ],
                    "bridges": {
                        "same": "Обезьяны исчезают. Вожак оставляет вам что-то. Камень. Странный. Тёплый.",
                        "soft": "Они уходят в кроны. Сумка остаётся на земле. Целая. Даже еда на месте.",
                        "mixed": "Стая расходится. Одна обезьяна смотрит на вас. Долго. Потом прыгает следом. Не отстаёт.",
                    }
                },
                {
                    "text": "?? Вы нашли тело. Это один из прошлой экспедиции. Рядом — дневник. Открыт на последней странице.",
                    "options": [
                        {"text": "Прочитаю дневник", "soft": False},
                        {"text": "Закрою и похороню тело", "soft": True},
                        {"text": "Отдам дневник командиру", "soft": False},
                    ],
                    "bridges": {
                        "same": "Последняя запись: «Он не зверь. Он страж». Больше ничего. Ни имени, ни даты.",
                        "soft": "Вы копаете яму. Земля мягкая. Слишком мягкая. Будто её уже копали.",
                        "mixed": "Командир читает. Молча. Потом рвёт страницу. И идёт дальше. Не оборачивается.",
                    }
                },
                {
                    "text": "?? Впереди — река. Мост разрушен. Напарник видит брод. Течение сильное. Вода мутная.",
                    "options": [
                        {"text": "Пойду первым — проверю", "soft": False},
                        {"text": "Пусть он идёт первым", "soft": False},
                        {"text": "Перейдём вместе, держась за руки", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вода холодная. На середине вы видите: на дне — кости. Много. Вы не говорите об этом.",
                        "soft": "Течение сбивает с ног. Но вы держитесь. Берег близко. Совсем близко.",
                        "mixed": "Один из вас оступается. Второй тянет. Вы на берегу. Мокрые. Живые. И молчите.",
                    }
                },
            ]
        },
        {
            "name": "?? Логово зверя",
            "intro": "Джунгли расступаются. Впереди — пещера. У входа — кости. Свежие. Из глубины — дыхание. Тяжёлое. Ровное. Зверь не спит. Он ждёт.",
            "questions": [
                {
                    "text": "?? Вы стоите у входа. Кости хрустят под ногами. Дыхание — ближе. Тяжелее.",
                    "options": [
                        {"text": "Войду сразу", "soft": False},
                        {"text": "Подожду — пусть выйдет сам", "soft": True},
                        {"text": "Разожгу огонь — отпугну", "soft": False},
                    ],
                    "bridges": {
                        "same": "Из пещеры выходит зверь. Огромный. Смотрит на вас. Ждёт. Не нападает.",
                        "soft": "Дыхание стихает. Вы ждёте час. Два. Наконец — тишина. Он ушёл.",
                        "mixed": "Огонь пляшет на стенах. Зверь рычит. Но не выходит. Боится.",
                    }
                },
                {
                    "text": "??? Зверь говорит человеческим голосом: «Я ждал вас. Вы пришли за камнем?»",
                    "options": [
                        {"text": "Да, скажу правду", "soft": False},
                        {"text": "Совру — скажу, что заблудились", "soft": False},
                        {"text": "Спрошу, откуда он знает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Честно. Хорошо». Отходит в сторону. Пропускает.",
                        "soft": "Он смеётся. «Ложь. Я чувствую её. Но мне нравится ваша смелость».",
                        "mixed": "Он молчит. Смотрит. Проходит минута. Две. Он не двигается. И вы тоже.",
                    }
                },
                {
                    "text": "?? Зверь говорит: «Камень даёт силу. Но берёт память. Один из вас должен его взять. Кто?»",
                    "options": [
                        {"text": "Возьму я", "soft": True},
                        {"text": "Пусть возьмёт напарник", "soft": False},
                        {"text": "Откажемся оба — оно того не стоит", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Так и будет». Пещера начинает светиться. Мягко. Тепло.",
                        "soft": "Он говорит: «Хорошо. Идите. Я запомню вас». И закрывает глаза.",
                        "mixed": "Он рычит. «Трусы. Или мудрецы». Свет гаснет. Пещера становится обычной.",
                    }
                },
                {
                    "text": "?? Вы вышли из пещеры. Джунгли расступаются. Впереди — лагерь. И рассвет.",
                    "options": [
                        {"text": "Обниму напарника — мы выжили", "soft": True},
                        {"text": "Отойду в сторону — надо подумать", "soft": False},
                        {"text": "Промолчу — не знаю, что сказать", "soft": True},
                    ],
                    "bridges": {
                        "same": "Лагерь встречает вас тишиной. Командир смотрит. Ждёт ответа. Но вы не знаете, что сказать.",
                        "soft": "Солнце встаёт. Джунгли за спиной замолкают. Впервые за всё время. Совсем тихо.",
                        "mixed": "Вы идёте к лагерю. Каждый — своей дорогой. Но рядом. Пока рядом.",
                    }
                },
            ]
        },
    ],
    "flag_question": 1,
    "flag_options": ["Спрошу, что он имеет в виду", "Поблагодарю и вернусь в палатку", "Расскажу командиру"],
    "flag_effects": {
        "0": {"target_question": 8, "add_text": "Зверь говорит: «Ты знал. И всё равно пришёл. Смело»."},
        "1": {"target_question": 8, "add_text": "Зверь говорит: «Ты не вмешался. Это мудрость. Или трусость»."},
        "2": {"target_question": 8, "add_text": "Зверь говорит: «Ты предал того, кто тебе доверился. Я запомню»."},
    }
}

DUNGEONS["artist"] = {
    "name": "?? Мастерская Художника",
    "phases": [
        {
            "name": "??? Мастерская Художника",
            "intro": "Вы находите мастерскую случайно. Дверь приоткрыта, из щели идёт свет — тёплый, мягкий. Внутри — холсты. Много. Одни стоят на мольбертах, другие висят на стенах. И все они двигаются. Не сильно. Тени. Но двигаются.",
            "questions": [
                {
                    "text": "??? Вы входите. Холсты двигаются, будто дышат. Из одного — маленькая тень выскальзывает и убегает под стол.",
                    "options": [
                        {"text": "Поймаю тень — посмотрю, что это", "soft": False},
                        {"text": "Осмотрю холсты — что на них нарисовано?", "soft": True},
                        {"text": "Пройду к большой картине — она светится", "soft": True},
                    ],
                    "bridges": {
                        "same": "Тень убегает, но оставляет след. Мокрый. Как краска. Вы идёте дальше.",
                        "soft": "На холстах — пейзажи. Леса, горы, замки. И люди. Они смотрят на вас. Или это игра света.",
                        "mixed": "Большая картина манит. Но подойти трудно — будто воздух густой. Как смола.",
                    }
                },
                {
                    "text": "?? На стуле лежит палитра. Краски свежие. Но стул пуст. А мастерская — заброшена. Уже давно.",
                    "options": [
                        {"text": "Возьму палитру — посмотрю поближе", "soft": False},
                        {"text": "Осмотрюсь — есть ли следы недавнего присутствия", "soft": True},
                        {"text": "Подойду к большому холсту — он светится", "soft": True},
                    ],
                    "bridges": {
                        "same": "Палитра тёплая. Как будто кто-то только что её держал. Но никого нет.",
                        "soft": "Вы находите следы. Свежие. Свечи, хлеб, старая кружка. Кто-то жил здесь. Живёт.",
                        "mixed": "Холст манит. Свет изнутри — ровный, спокойный. Как сердце. Как дыхание.",
                    }
                },
                {
                    "text": "?? Из большой картины вырывается существо. Странное — будто нарисованное. Оно не нападает. Оно пугает. Шипит, машет руками. Ищет выход.",
                    "options": [
                        {"text": "Попробую его успокоить", "soft": True},
                        {"text": "Нападу на него — оно опасно", "soft": False},
                        {"text": "Позову напарника — решим вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Существо замирает. Смотрит на вас. И… кивает. Будто поняло.",
                        "soft": "Вы нападаете, и существо… плачет. Оно не хочет драться. Оно просто хочет домой.",
                        "mixed": "Вы зовёте напарника. Существо смотрит на вас двоих. И что-то в его взгляде меняется.",
                    }
                },
            ]
        },
        {
            "name": "??? Нарисованные пейзажи",
            "intro": "Вы подходите к картине. Она больше, чем казалась. Краска свежая, будто нанесли вчера. Вы протягиваете руку — и она уходит внутрь. Как в воду. И вы следуете.",
            "questions": [
                {
                    "text": "?? Мир вокруг слишком идеальный. Трава не мнётся. Ветер не сдувает. Птицы летят, но не машут крыльями.",
                    "options": [
                        {"text": "Пойду дальше — разберусь по ходу", "soft": False},
                        {"text": "Осмотрюсь — поищу того, кто здесь живёт", "soft": True},
                        {"text": "Попробую что-то изменить — сломать идеальность", "soft": False},
                    ],
                    "bridges": {
                        "same": "Мир не реагирует. Он просто есть. И вы идёте. Как по музею.",
                        "soft": "Вы находите тропу. Утоптанную. Кто-то ходит здесь часто.",
                        "mixed": "Вы ломаете ветку. И она… исчезает. Растворяется. Будто её и не было.",
                    }
                },
                {
                    "text": "?? На поляне — существа. Нарисованные. Они сидят у костра. И поют. Тихие песни, которых вы не знаете.",
                    "options": [
                        {"text": "Подойду — послушаю", "soft": True},
                        {"text": "Обойду — не хочу мешать", "soft": True},
                        {"text": "Спрошу — где найти Художника", "soft": False},
                    ],
                    "bridges": {
                        "same": "Они замолкают. Смотрят на вас. И один говорит: «Он ждал вас. Давно».",
                        "soft": "Вы проходите мимо. Песня стихает. Но не обиженно. Просто тише.",
                        "mixed": "Вы спрашиваете, и один из них показывает рукой. В сторону замка. На холме.",
                    }
                },
                {
                    "text": "??? У дороги — дом. Маленький. Покосившийся. Но живой. Внутри — свет. И тихая песня. Кто-то поёт.",
                    "options": [
                        {"text": "Загляну внутрь", "soft": False},
                        {"text": "Постучусь", "soft": True},
                        {"text": "Остановлюсь и послушаю", "soft": True},
                    ],
                    "bridges": {
                        "same": "В доме — старик. Он поёт. И не оборачивается. Будто вас нет.",
                        "soft": "Вы стучите. Тишина. Потом: «Уходите. Он не вернётся». Голос старческий.",
                        "mixed": "Вы слушаете. Песня стихает. Старик говорит: «Он там. В замке. И он счастлив».",
                    }
                },
                {
                    "text": "??? Тропа расходится. Одна ведёт к замку на холме. Другая — в лес. Тёмный. Незваный.",
                    "options": [
                        {"text": "Пойду к замку — там Художник", "soft": False},
                        {"text": "Пойду в лес — может, там что-то важное", "soft": True},
                        {"text": "Спрошу напарника — что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вы идёте к замку. Он всё ближе. И свет в его окнах — ярче.",
                        "soft": "В лесу темно, но не страшно. Вы находите поляну. И на ней — старую кисть. Огромную.",
                        "mixed": "Вы спрашиваете напарника. И тропа… исчезает. Остаётся только одна. К замку.",
                    }
                },
            ]
        },
        {
            "name": "?? Сказочный замок",
            "intro": "Замок стоит на холме. Он не настоящий. Он нарисованный. Но он живой — окна светятся, двери скрипят, а из труб идёт дым. Вы входите. В тронном зале — Художник. Он старый. Худой. Уставший. Но глаза у него светятся. Он счастлив.",
            "questions": [
                {
                    "text": "?? Художник сидит на троне. Он смотрит на вас. И говорит: «Вы пришли. Я ждал. Но я не вернусь».",
                    "options": [
                        {"text": "Спрошу, почему он не вернётся", "soft": True},
                        {"text": "Скажу прямо — он разрушает реальность", "soft": False},
                        {"text": "Промолчу — пусть говорит сам", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Я знаю. Но там — пустота. А здесь — всё».",
                        "soft": "Он опускает голову. «Там я умираю. А здесь — живу».",
                        "mixed": "Он смотрит на вас долго. «Вы не понимаете. Никто не понимает».",
                    }
                },
                {
                    "text": "?? Художник говорит: «Меня не приняли. Никто. Никогда. Я был странным. Я был лишним. А здесь — я нужен. Здесь — я творец».",
                    "options": [
                        {"text": "Скажу, что это иллюзия — реальность важнее", "soft": False},
                        {"text": "Промолчу — это его боль", "soft": True},
                        {"text": "Спрошу, пробовал ли он вернуться и изменить что-то", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он смеётся. Горько. «Менять? Что менять? Себя? Я пробовал. Не вышло».",
                        "soft": "Он молчит. И в тишине слышно — где-то в замке — тихая песня. Кто-то поёт.",
                        "mixed": "Он замирает. «Вернуться… и изменить… Я не думал об этом». Он говорит это впервые.",
                    }
                },
                {
                    "text": "?? Художник говорит: «Вы можете уйти. Я не держу. Но если вы закроете портал — я умру. Здесь. В своём мире».",
                    "options": [
                        {"text": "Останусь — пусть решает сам", "soft": True},
                        {"text": "Уйду — это не моя война", "soft": False},
                        {"text": "Промолчу — пусть решает напарник", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Спасибо». И замок начинает светиться. Ярче. Ярче.",
                        "soft": "Он смеётся. «Разумно. Но я останусь здесь. Навсегда».",
                        "mixed": "Вы молчите, и Художник отступает. Он не ожидал, что вы решите вместе.",
                    }
                },
                {
                    "text": "?? Художник стоит у портала. За его спиной — его мир. Перед ним — реальность. Он говорит: «Я не хочу уходить. Но и вас держать не могу». У вас есть один момент, чтобы выбрать.",
                    "options": [
                        {"text": "Убедить его закрыть портал изнутри", "soft": True},
                        {"text": "Уйти и оставить всё как есть", "soft": False},
                        {"text": "Предложить ему нарисовать новую дверь", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вы говорите с ним. Долго. Он слушает. И — соглашается. Он поворачивается к порталу и кладёт ладонь на раму. Портал гаснет — тихо, без вспышек. Художник улыбается. Впервые за долгое время. И закрывает глаза.",
                        "soft": "Вы уходите. Портал остаётся открытым. Существа продолжат вырываться. Художник останется счастливым. А реальность — пострадает. Медленно. Но пострадает.",
                        "mixed": "Вы предлагаете нарисовать новую дверь. Он задумывается. Долго. Потом кивает. Берёт кисть. И рисует — прямо в воздухе. Дверь появляется. Маленькая. Тихая. Его мир остаётся целым. И ваш — тоже.",
                    }
                },
            ]
        },
    ],
    "flag_question": 2,
    "flag_options": ["Попробую его успокоить", "Нападу на него — оно опасно", "Позову напарника — решим вместе"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Художник говорит: «Ты не испугался. Ты понял, что они не злые. Спасибо»."},
        "1": {"target_question": 7, "add_text": "Художник говорит: «Ты ударил того, кто просто хотел домой. Я это видел»."},
        "2": {"target_question": 7, "add_text": "Художник говорит: «Ты не решил сам. Но ты не один. Это тоже важно»."},
    }
}
DUNGEONS["inferno"] = {
    "name": "?? Цитадель Инферно",
    "phases": [
        {
            "name": "?? Демонические врата",
            "intro": "Земля здесь чёрная. Трава не растёт. Воздух горячий и сухой, будто кто-то дышит вам в затылок. Впереди — врата. Из чёрного камня. Они дышат. Из щелей идёт пар. И вы понимаете: это не метафора. Они действительно дышат.",
            "questions": [
                {
                    "text": "?? Врата стоят перед вами. На арке вырезано: «Здесь начинается твой конец». Пар стелется по земле.",
                    "options": [
                        {"text": "Войду сразу — чего тянуть", "soft": False},
                        {"text": "Осмотрю врата — поищу другой вход", "soft": True},
                        {"text": "Спрошу напарника, что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Врата открываются сами. За ними — лестница. Уходит вниз, в темноту. И оттуда тянет холодом. Не паром. Холодом.",
                        "soft": "Вы находите сбоку дверь. Маленькую. Она приоткрыта. Кто-то прошёл здесь недавно. И не вернулся.",
                        "mixed": "Из темноты выходит страж. Он не демон. Он человек. Но глаза у него пустые. Как у куклы.",
                    }
                },
                {
                    "text": "?? Страж говорит: «Я открою вам путь. Но один из вас должен назвать своё самое большое сожаление. Вслух. И не соврать».",
                    "options": [
                        {"text": "Назову первым", "soft": True},
                        {"text": "Совру — назову не то", "soft": False},
                        {"text": "Откажусь — это личное", "soft": False},
                    ],
                    "bridges": {
                        "same": "Страж кивает. Врата открываются. «Проходите. Он ждёт». Он не говорит, кто «он».",
                        "soft": "Он слушает. Молча. Потом говорит: «Все так говорят. И все врут». И отворачивается.",
                        "mixed": "Он смеётся. «Сожаления — это роскошь. Здесь их нет». Он больше не смотрит на вас.",
                    }
                },
                {
                    "text": "?? Вы вошли. Внутри — зал. Пустой. В центре — фигура. Она не двигается. И не дышит. Но вы чувствуете: она смотрит. Именно на вас.",
                    "options": [
                        {"text": "Подойду к ней", "soft": False},
                        {"text": "Останусь у входа — подожду", "soft": True},
                        {"text": "Осмотрю зал — поищу выходы", "soft": True},
                    ],
                    "bridges": {
                        "same": "Фигура поднимает голову. «Наконец-то. Я ждал вас». Голос — как скрежет камня.",
                        "soft": "В зале — семь дверей. Каждая ведёт вниз. Каждая — в свой грех. Вы не знаете, какой выбрать.",
                        "mixed": "Из фигуры поднимается дым. Он собирается в слова. «Выберите дверь». И замолкает.",
                    }
                },
            ]
        },
        {
            "name": "??? Тропа греха",
            "intro": "Семь дверей. Вы открываете первую. За ней — коридор. Вторую. Третью. Каждая ведёт вниз. И с каждым шагом становится темнее. Не снаружи. Внутри.",
            "questions": [
                {
                    "text": "?? Первая дверь — «Жадность». Внутри — гора золота. Голос шепчет: «Возьми сколько сможешь. Никто не узнает».",
                    "options": [
                        {"text": "Возьму немного — на дорогу пригодится", "soft": False},
                        {"text": "Не возьму ничего", "soft": True},
                        {"text": "Спрошу напарника, что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Золото рассыпается в пыль. Дверь закрывается. Вы идёте дальше. Пыль на руках не оттирается.",
                        "soft": "Голос замолкает. В тишине вы слышите чужое дыхание. Близко. Очень близко.",
                        "mixed": "Пол дрожит. Из-под золота выползают тени. Они голодны. И они смотрят на вас.",
                    }
                },
                {
                    "text": "?? Вторая дверь — «Знание». Внутри — книга. Открыта. На странице — имя того, кто вас предаст.",
                    "options": [
                        {"text": "Прочитаю", "soft": False},
                        {"text": "Закрою книгу", "soft": True},
                        {"text": "Сожгу её", "soft": False},
                    ],
                    "bridges": {
                        "same": "Книга захлопывается сама. Из неё вылетает пепел. Он пахнет домом. Странно.",
                        "soft": "Вы не успеваете прочитать. Страница пустеет. Остаётся только запах чернил.",
                        "mixed": "Пламя пляшет. Кто-то кричит. Голос знакомый. Но вы не можете вспомнить чей. И не хотите.",
                    }
                },
                {
                    "text": "????? Третья дверь — «Похоть». Внутри — человек. Тот, с кем у тебя была невзаимная любовь. Он улыбается. Так, как не улыбался тогда.",
                    "options": [
                        {"text": "Подойду к нему", "soft": False},
                        {"text": "Отвернусь и уйду", "soft": True},
                        {"text": "Спрошу, зачем он здесь", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он исчезает. На полу остаётся кольцо. Простое. Но тёплое. Как живое.",
                        "soft": "Он говорит: «Ты забыл меня. Но я помню тебя». И растворяется. Медленно.",
                        "mixed": "Он смеётся. «Ты сам пришёл сюда. Ты хотел меня увидеть». Он прав. И вы это знаете.",
                    }
                },
                {
                    "text": "?? Четвёртая дверь — «Гордость». Внутри — сфера. Она показывает: в чём ты лучше других. Всё, что ты о себе думаешь. И больше.",
                    "options": [
                        {"text": "Посмотрю — интересно", "soft": False},
                        {"text": "Отвернусь — я не лучше и не хуже", "soft": True},
                        {"text": "Разобью сферу — не хочу знать", "soft": False},
                    ],
                    "bridges": {
                        "same": "Сфера гаснет. Из неё выходит дым. Он пахнет ладаном. И чем-то ещё. Знакомым.",
                        "soft": "Вы не смотрите. Сфера трескается сама. Осколки падают к ногам. Острые.",
                        "mixed": "Сфера загорается ярче. В ней — ваше отражение. Оно улыбается. Но это не вы.",
                    }
                },
            ]
        },
        {
            "name": "??? Цитадель Предательства",
            "intro": "Коридор заканчивается. Вы выходите на развалины старого города. Дома — как скелеты. Ветер гонит пыль по площади. В центре стоит тот, кого вы видели вначале. Он улыбается.",
            "questions": [
                {
                    "text": "??? Он говорит: «Вы прошли. Почти. Осталось последнее». Он не уточняет, что. Ждёт, что вы спросите.",
                    "options": [
                        {"text": "Спрошу, что он хочет", "soft": True},
                        {"text": "Потребую отпустить нас", "soft": False},
                        {"text": "Промолчу — пусть говорит первым", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он встаёт. «Я хочу одно. Ваше слово. Что вы готовы отдать друг за друга?»",
                        "soft": "Он говорит: «Вы интереснее, чем я думал. Жаль будет вас убивать». И это не угроза. Это факт.",
                        "mixed": "Он поднимает руку. Двери закрываются. Выхода нет. Совсем.",
                    }
                },
                {
                    "text": "?? Он говорит: «Один из вас останется здесь. Навсегда. Другой уйдёт. Кто останется?»",
                    "options": [
                        {"text": "Останусь я", "soft": True},
                        {"text": "Откажусь выбирать — буду искать выход", "soft": False},
                        {"text": "Соглашусь с условием, но попрошу отсрочку", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Слово сказано». Развалины начинают светиться. Тускло. Красным.",
                        "soft": "Он смеётся. «Хорошо. Я люблю тех, кто не боится». И отступает.",
                        "mixed": "Он хлопает в ладоши. «Трус. Но живой. Забавно». И исчезает.",
                    }
                },
                {
                    "text": "?? Он говорит: «Есть третий путь. Убей напарника — и получишь силу».",
                    "options": [
                        {"text": "Откажусь — даже не думай", "soft": True},
                        {"text": "Спрошу, что он предлагает конкретно", "soft": False},
                        {"text": "Промолчу — пусть решает напарник", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он встаёт. «Достойно». Из земли вылетает искра. Она падает к вашим ногам. И гаснет.",
                        "soft": "Он говорит: «Хорошо. Свободны». Стены рушатся. Вы бежите к выходу. Вдвоём.",
                        "mixed": "Он поднимает руку. Развалины дрожат. Пол трескается под ногами. Но вы стоите.",
                    }
                },
                {
                    "text": "?? Вы выбрались наружу. Цитадель рушится. Позади — огонь. Впереди — рассвет.",
                    "options": [
                        {"text": "Присяду на землю — передохнуть", "soft": True},
                        {"text": "Отойду в сторону — надо подумать", "soft": False},
                        {"text": "Осмотрюсь — куда нас вынесло", "soft": False},
                    ],
                    "bridges": {
                        "same": "Огонь гаснет. Пепел оседает на плечи. Вы идёте молча. Сил говорить нет.",
                        "soft": "Рассвет золотой. Где-то поют птицы. Впервые за всё время. Совсем рядом.",
                        "mixed": "Вы идёте рядом. Но каждый — в свою сторону. И это нормально. Так бывает.",
                    }
                },
            ]
        },
    ],
    "flag_question": 3,
    "flag_options": ["Возьму немного — на дорогу пригодится", "Не возьму ничего", "Спрошу напарника, что он думает"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Фигура говорит: «Ты взял золото. Я знал. Все берут. И все жалеют»."},
        "1": {"target_question": 7, "add_text": "Фигура говорит: «Ты не взял. Странно. Может, ты не такой, как все»."},
        "2": {"target_question": 7, "add_text": "Фигура говорит: «Ты не решил сам. И это — твоя слабость»."},
    }
}

DUNGEONS["cathedral"] = {
    "name": "??? Собор Тёмной Владычицы",
    "phases": [
        {
            "name": "?? Кристальная тропа",
            "intro": "Тропа начинается сразу за лесом. Кристаллы растут прямо из земли — высокие, как деревья. Они переливаются розовым, синим, золотым. И поют. Каждый — своим голосом.",
            "questions": [
                {
                    "text": "?? Тропа уходит вверх, к собору. Пение кристаллов становится громче. Один из них трещит под ногой. Свет из трещины бьёт в небо.",
                    "options": [
                        {"text": "Пойду быстрее — хочу услышать собор", "soft": False},
                        {"text": "Остановлюсь и послушаю кристаллы", "soft": True},
                        {"text": "Подниму один кристалл — рассмотрю", "soft": True},
                    ],
                    "bridges": {
                        "same": "Пение стихает. Тропа выводит к воротам. Они открыты. Вас ждут. Странно, но вы это чувствуете.",
                        "soft": "Один кристалл трескается под ногой. Из него выходит свет. Тёплый. И гаснет.",
                        "mixed": "Пение становится громче. Кто-то идёт за вами. Но когда оборачиваетесь — никого.",
                    }
                },
                {
                    "text": "?? У ворот стоит жрица. Она слепа. Она говорит: «Владычица ждёт. Оставь здесь то, что тебе дорого».",
                    "options": [
                        {"text": "Спрошу, что именно нужно оставить", "soft": False},
                        {"text": "Оставлю что-то своё — без слов", "soft": True},
                        {"text": "Откажусь — ничего не оставлю", "soft": False},
                    ],
                    "bridges": {
                        "same": "Жрица кивает. «Проходите. Она увидит вас». Дверь открывается сама.",
                        "soft": "Она берёт вашу вещь. Кладёт в нишу. Ниша закрывается. И вы слышите — там что-то шевелится.",
                        "mixed": "Она молчит. Потом говорит: «Все так говорят. И все возвращаются». Она не улыбается.",
                    }
                },
                {
                    "text": "??? Внутри собора — темно. Свечи горят сами. На алтаре — статуя женщины из тьмы. Она прекрасна. И страшна. Одновременно.",
                    "options": [
                        {"text": "Подойду к алтарю", "soft": False},
                        {"text": "Останусь у входа — осмотрюсь", "soft": True},
                        {"text": "Спрошу напарника, что он чувствует", "soft": True},
                    ],
                    "bridges": {
                        "same": "Статуя открывает глаза. «Я ждала вас. Обоих». Голос — как шёпот ветра.",
                        "soft": "Свечи дрожат. Тени на стенах двигаются. Будто живые. Они наблюдают.",
                        "mixed": "Из статуи выходит голос. «Вы пришли за ответом. Но ответ — это вы». И замолкает.",
                    }
                },
            ]
        },
        {
            "name": "?? Мост над Бездной",
            "intro": "Владычица ведёт вас вглубь собора. Внизу — бездна. Не пропасть. Именно бездна. Она дышит. Через неё перекинут мост. Тонкий. Как нить.",
            "questions": [
                {
                    "text": "?? Владычица говорит: «Пройдите мост. Он тонкий. Не смотрите вниз». Она не шутит.",
                    "options": [
                        {"text": "Пойду первым", "soft": False},
                        {"text": "Пойдём вместе, держась за руки", "soft": True},
                        {"text": "Загляну вниз — интересно", "soft": False},
                    ],
                    "bridges": {
                        "same": "Мост не дрогнул. Вы на другой стороне. Дверь открыта. И за ней — тишина.",
                        "soft": "Мост качается. Но вы идёте ровно. Бездна молчит. Она уважает смелых.",
                        "mixed": "Один из вас смотрит вниз. И видит там что-то. Себя. Такого, каким был когда-то.",
                    }
                },
                {
                    "text": "??? В бездне — зеркало. Оно показывает вас. Такими, какими могли бы стать. Если бы выбрали иначе.",
                    "options": [
                        {"text": "Посмотрю внимательно", "soft": False},
                        {"text": "Отвернусь — это ложь", "soft": True},
                        {"text": "Плюну вниз — знаю, что это", "soft": False},
                    ],
                    "bridges": {
                        "same": "Зеркало трескается. Осколки падают в бездну. Без звука. Совсем без звука.",
                        "soft": "Вы не смотрите. Зеркало гаснет само. И бездна замолкает. На время.",
                        "mixed": "Отражение улыбается. Оно знает что-то, чего не знаете вы. И не скажет.",
                    }
                },
                {
                    "text": "??? На середине моста — свеча. Горит синим. Пламя не двигается. Совсем. Будто застыло.",
                    "options": [
                        {"text": "Затушу", "soft": False},
                        {"text": "Оставлю гореть", "soft": True},
                        {"text": "Возьму с собой", "soft": False},
                    ],
                    "bridges": {
                        "same": "Огонь гаснет. Стало темнее. Но видно дальше. Странно, но так.",
                        "soft": "Огонь горит. Тепло разливается по телу. И страх уходит. Не весь. Но уходит.",
                        "mixed": "Пламя дрожит. Оно смотрит на вас. Оно ждёт. Чего — неизвестно.",
                    }
                },
                {
                    "text": "?? Владычица говорит: «Ты можешь спросить меня об одном. Что хочешь знать?»",
                    "options": [
                        {"text": "Спрошу о своём будущем", "soft": False},
                        {"text": "Спрошу о напарнике — кто он на самом деле", "soft": False},
                        {"text": "Откажусь — не всё нужно знать", "soft": True},
                    ],
                    "bridges": {
                        "same": "Она смеётся. «Будущее — это ложь, которую мы рассказываем себе». И отворачивается.",
                        "soft": "Она молчит. Долго. Потом говорит: «Ты мудрее, чем кажешься». И это правда.",
                        "mixed": "Она говорит: «Он не тот, кем кажется. Но и ты — не тот». И исчезает.",
                    }
                },
            ]
        },
        {
            "name": "?? Покои Ночи",
            "intro": "Владычица ведёт вас в свои покои. Здесь нет света. Только тьма. Но вы видите всё. И это самое странное.",
            "questions": [
                {
                    "text": "?? Она садится на трон. Тьма вокруг сгущается. Она ждёт. Вы чувствуете — это последний разговор.",
                    "options": [
                        {"text": "Спрошу, зачем мы здесь", "soft": True},
                        {"text": "Промолчу и буду ждать", "soft": True},
                        {"text": "Потребую объяснений", "soft": False},
                    ],
                    "bridges": {
                        "same": "Она садится на трон. «Здесь решается всё». Голос — тихий. Но слышно каждое слово.",
                        "soft": "Она говорит: «Ты боишься. Это хорошо. Страх — это честность». Она не улыбается.",
                        "mixed": "Она поднимает руку. Стены начинают дышать. Медленно. Ровно. Как живое существо.",
                    }
                },
                {
                    "text": "?? Она говорит: «Я могу сделать одного из вас счастливым. А другого — несчастным. Кого выбрать?»",
                    "options": [
                        {"text": "Пусть счастлив будет напарник", "soft": True},
                        {"text": "Пусть счастлив буду я", "soft": False},
                        {"text": "Откажусь — мы либо оба, либо никто", "soft": True},
                    ],
                    "bridges": {
                        "same": "Она кивает. «Слово сказано». Тьма сгущается. И вы чувствуете, что что-то изменилось.",
                        "soft": "Она улыбается. «Хорошо. Я люблю тех, кто не боится». И отступает.",
                        "mixed": "Она смеётся. «Все выбирают одно. И все жалеют». Она знает, о чём говорит.",
                    }
                },
                {
                    "text": "?? Она говорит: «Предай свои принципы — и вы оба сможете уйти. Прямо сейчас».",
                    "options": [
                        {"text": "Откажусь — принципы не продаются", "soft": True},
                        {"text": "Спрошу, что именно нужно предать", "soft": False},
                        {"text": "Соглашусь — что тут такого", "soft": False},
                    ],
                    "bridges": {
                        "same": "Она встаёт. «Достойно». Свет пробивается через тьму. Впервые. И ослепляет.",
                        "soft": "Она говорит: «Хорошо. Свободны». Стены рушатся. Вы бежите к выходу. Успеваете.",
                        "mixed": "Она поднимает руку. Собор дрожит. Пол трескается под ногами. Но вы стоите.",
                    }
                },
                {
                    "text": "?? Собор рушится за спиной. Осколки кристаллов разлетаются по траве. Розовые, синие, золотые. Как в первый раз.",
                    "options": [
                        {"text": "Возьму напарника за руку", "soft": True},
                        {"text": "Отойду на пару шагов — надо выдохнуть", "soft": False},
                        {"text": "Сяду на камень — ноги не держат", "soft": True},
                    ],
                    "bridges": {
                        "same": "Кристаллы гаснут один за другим. На траве остаётся только свет. И тишина.",
                        "soft": "Утро розовое. Тёплое. Пахнет мокрой землёй и свободой. И это лучший запах на свете.",
                        "mixed": "Тропа расходится в две стороны. И это впервые не кажется неправильным. Так и должно быть.",
                    }
                },
            ]
        },
    ],
    "flag_question": 5,
    "flag_options": ["Затушу", "Оставлю гореть", "Возьму с собой"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Владычица говорит: «Ты погасил свет. В моём соборе. Смело. И глупо»."},
        "1": {"target_question": 7, "add_text": "Владычица говорит: «Ты оставил огонь. Он горит до сих пор. Спасибо»."},
        "2": {"target_question": 7, "add_text": "Владычица говорит: «Ты унёс мой свет. Но он не твой. Верни»."},
    }
}

DUNGEONS["valley"] = {
    "name": "??? Непроходимая долина",
    "phases": [
        {
            "name": "??? Дорога в долину",
            "intro": "Дорога упирается в скалы, и дальше остаётся только узкая тропа — одна, другой нет. Туман стоит стеной у входа в долину, и в этой тишине слышно собственное сердце. Оно бьётся чаще, чем должно.",
            "questions": [
                {
                    "text": "??? Тропа узкая, слева — обрыв, справа — отвесная скала. А впереди — туман, который не расходится, будто ждёт, когда вы сделаете шаг.",
                    "options": [
                        {"text": "Пойду первым — проверю тропу", "soft": False},
                        {"text": "Пойдём рядом, шаг в шаг", "soft": True},
                        {"text": "Подожду, пока туман рассеется", "soft": True},
                    ],
                    "bridges": {
                        "same": "Тропа выводит к развилке, и камень под ногами оказывается тёплым — будто кто-то сидел здесь только что и ушёл.",
                        "soft": "Туман не расходится. Он будто ждёт, когда вы сделаете первый шаг. И вы делаете.",
                        "mixed": "Из-под ног сыпется камень, и он падает вниз долго, очень долго — и не достигает дна.",
                    }
                },
                {
                    "text": "?? На тропе сидит старик. Он не двигается и смотрит на вас внимательно. «Проводник нужен?» — спрашивает он.",
                    "options": [
                        {"text": "Найму — с проводником безопаснее", "soft": True},
                        {"text": "Откажусь — сами дойдём", "soft": False},
                        {"text": "Расспрошу его о долине — что там?", "soft": True},
                    ],
                    "bridges": {
                        "same": "Старик идёт впереди и не оглядывается ни разу — будто знает, что вы идёте следом, будто иначе и быть не может.",
                        "soft": "Он остаётся на камне. «Дураки. Все умирают», — говорит он и замолкает. Кажется, он умер ещё до вашего прихода.",
                        "mixed": "Он смотрит на вас долго, потом встаёт и идёт молча. Вы — следом. Тоже молча.",
                    }
                },
                {
                    "text": "??? Ночь. Вы разбили лагерь у входа в долину, и из тумана доносятся звуки шагов. Много шагов, и они приближаются.",
                    "options": [
                        {"text": "Выйду проверить один", "soft": False},
                        {"text": "Притворюсь спящим и буду слушать", "soft": True},
                        {"text": "Разожгу костёр ярче — отпугну", "soft": False},
                    ],
                    "bridges": {
                        "same": "Шаги стихают к рассвету, и утром наступает тишина — обычная, будто ночью ничего не было. Но вы знаете — было.",
                        "soft": "Вы лежите без сна, и что-то ходит вокруг костра всю ночь. Утром костёр потушен, хотя вы его не тушили.",
                        "mixed": "Кто-то стоит над вами, вы чувствуете дыхание, а потом — тишина и утро. Вы живы. Пока.",
                    }
                },
            ]
        },
        {
            "name": "?? Каменный лабиринт",
            "intro": "Туман расходится — не сам, его разгоняет ветер. За туманом открывается лабиринт: каменный, древний, и тишина в нём особая, гулкая, как в склепе.",
            "questions": [
                {
                    "text": "?? Перед вами три коридора, и на каждом вытиснен символ: солнце, луна, звезда. Символы свежие — кто-то сделал их недавно.",
                    "options": [
                        {"text": "Пойду к солнцу", "soft": False},
                        {"text": "Пойду к луне", "soft": True},
                        {"text": "Пойду к звезде", "soft": True},
                    ],
                    "bridges": {
                        "same": "Коридор сужается, и впереди появляется свет и голоса. Они говорят о вас на вашем языке, но вы их не знаете.",
                        "soft": "Коридор идёт вниз, становится холоднее, стены влажные, и вы слышите, как капает вода — регулярно, как метроном.",
                        "mixed": "Коридор петляет, и вы возвращаетесь к развилке. Но символов уже нет. Совсем.",
                    }
                },
                {
                    "text": "??? В полу — трещина, из которой идёт тёплый воздух. Он пахнет землёй и чем-то ещё — старым, очень старым.",
                    "options": [
                        {"text": "Спущусь первым", "soft": False},
                        {"text": "Осмотрю трещину — проверю глубину", "soft": True},
                        {"text": "Спустимся вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Внизу — пещера, на стенах которой видны древние рисунки: люди, драконы, война. И среди них — вы двое, нарисованные сотни лет назад.",
                        "soft": "Трещина расширяется, вы падаете на камень и остаётесь целы. Но что-то внутри сломалось. Не кость — что-то другое.",
                        "mixed": "Внизу темно, но слышно дыхание — чьё-то большое, ровное, как у спящего.",
                    }
                },
                {
                    "text": "?? Перед вами — старый механизм с двумя рычагами. Надпись стёрта, но вы разбираете: «Один — жизнь. Другой — смерть».",
                    "options": [
                        {"text": "Дёрну первый", "soft": False},
                        {"text": "Дёрну второй", "soft": True},
                        {"text": "Не буду трогать — поищем обход", "soft": True},
                    ],
                    "bridges": {
                        "same": "Пол открывается, и вы падаете вниз, в ледяную воду. Но выбираетесь. Живые.",
                        "soft": "Камень уходит в сторону, открывая тайный проход — узкий, но проходимый. И вы идёте, один за другим.",
                        "mixed": "Рычаг ломается, и механизм смеётся. Или это эхо? Вы не знаете и не хотите знать.",
                    }
                },
                {
                    "text": "?? Впереди — подземная река с быстрым течением. На другом берегу вы видите закрытую древнюю дверь.",
                    "options": [
                        {"text": "Переплыву", "soft": False},
                        {"text": "Поищу мост", "soft": True},
                        {"text": "Свяжу верёвку и переберусь с её помощью", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вода ледяная, но вы на берегу. Дверь открыта — сама, никто её не открывал. Но она открыта.",
                        "soft": "Мост найден. Он старый и скрипит, но держит. Держит вас. Двоих.",
                        "mixed": "Течение сбивает с ног, вы хватаетесь за камень, пальцы скользят. Но вы держитесь. Каким-то чудом.",
                    }
                },
            ]
        },
        {
            "name": "?? Сокровищница Гильдии Авантюристов",
            "intro": "Дверь ведёт в огромный светлый зал, полный золота. Оружие, артефакты, монеты — всё, о чём мечтают авантюристы. И тишина. Абсолютная тишина.",
            "questions": [
                {
                    "text": "?? Горы золота, оружие на стенах, артефакты на постаментах. Всё блестит, и при этом — ни одной живой души. Только вы. И оно.",
                    "options": [
                        {"text": "Возьму немного — на память", "soft": False},
                        {"text": "Не возьму ничего — это не наше", "soft": True},
                        {"text": "Осмотрю артефакты — что здесь есть?", "soft": False},
                    ],
                    "bridges": {
                        "same": "Золото тускнеет. Оно здесь давно, слишком давно. И оно мёртвое, как и всё вокруг.",
                        "soft": "Вы идёте дальше, и сокровища остаются за спиной. Ждут. Но вы не оборачиваетесь. И правильно.",
                        "mixed": "Одна монета падает, и звон идёт по залу долго, слишком долго. И не стихает.",
                    }
                },
                {
                    "text": "?? На троне из золота сидит скелет, и в руках у него свиток. На свитке — имена всех, кто дошёл до этого зала. И умер.",
                    "options": [
                        {"text": "Прочитаю свиток", "soft": False},
                        {"text": "Оставлю — не хочу знать", "soft": True},
                        {"text": "Похороню скелет — по-человечески", "soft": True},
                    ],
                    "bridges": {
                        "same": "Последнее имя стёрто, будто кто-то не хотел, чтобы вы его прочли. Или боялся.",
                        "soft": "Свиток рассыпается в пыль, и пыль пахнет железом и чем-то ещё — старым, очень старым.",
                        "mixed": "Ваше имя появилось на свитке само. Буквы свежие, чернила ещё блестят.",
                    }
                },
                {
                    "text": "??? Из темноты звучит голос: «Если возьмёте хоть что-то — один из вас останется здесь навсегда. Второй уйдёт».",
                    "options": [
                        {"text": "Откажемся от сокровищ — оба уйдём", "soft": True},
                        {"text": "Возьму и останусь сам", "soft": True},
                        {"text": "Возьму и оставлю напарника", "soft": False},
                    ],
                    "bridges": {
                        "same": "Голос замолкает, золото гаснет, тьма сгущается. Но вы живы. И оба свободны.",
                        "soft": "Скелет на троне кивает. «Достойно». Дверь открывается, и вы уходите. Вдвоём.",
                        "mixed": "Трон трескается, и из него выходит тень. Она смотрит на вас долго, потом исчезает.",
                    }
                },
                {
                    "text": "?? Вы выбрались из долины. Позади — лабиринт, впереди — степь и ветер. Настоящий, свободный.",
                    "options": [
                        {"text": "Присяду на траву — передохну", "soft": True},
                        {"text": "Отойду на пару шагов — подышать", "soft": False},
                        {"text": "Осмотрюсь — куда нас вынесло", "soft": False},
                    ],
                    "bridges": {
                        "same": "Ветер стихает, и долина за спиной оседает. Навсегда. Будто и не было её.",
                        "soft": "Солнце встаёт, степь золотая, и пахнет полынью и свободой. Это лучший запах на свете.",
                        "mixed": "Трава холодная, но небо чистое. Впервые за долгое время вы дышите полной грудью.",
                    }
                },
            ]
        },
    ],
    "flag_question": 1,
    "flag_options": ["Найму — с проводником безопаснее", "Откажусь — сами дойдём", "Расспрошу его о долине — что там?"],
    "flag_effects": {
        "0": {"target_question": 9, "add_text": "Скелет говорит: «Ты доверился незнакомцу. Это редкость. И глупость. И смелость»."},
        "1": {"target_question": 9, "add_text": "Скелет говорит: «Ты не доверился. Разумно. Но одиноко»."},
        "2": {"target_question": 9, "add_text": "Скелет говорит: «Ты хотел знать. Это хорошо. Знание — сила»."},
    }
}
DUNGEONS["ziggurat"] = {
    "name": "??? Зиккурат Ложных Идолов",
    "phases": [
        {
            "name": "?? Лаборатория странного учёного",
            "intro": "Вы спускаетесь в подвал старого здания и находите то, что меньше всего ожидали: лабораторию. Она заброшена, но работает — где-то гудит аппаратура, мигают лампы. На столе лежит дневник. Открытый на последней странице. Будто его только что читали.",
            "questions": [
                {
                    "text": "?? Последняя запись в дневнике: «Я нашёл то, что искал. Но это не то, чем кажется». Чернила свежие, будто писали сегодня утром.",
                    "options": [
                        {"text": "Прочитаю дневник с начала", "soft": False},
                        {"text": "Закрою и уйду", "soft": True},
                        {"text": "Осмотрю лабораторию — поищу, что он нашёл", "soft": False},
                    ],
                    "bridges": {
                        "same": "Дневник рассыпается в руках, и на пол падает ключ — странной формы, будто из другого мира.",
                        "soft": "Вы не читаете. В тишине слышен только шорох бумаги за спиной, хотя ветра здесь нет.",
                        "mixed": "Страницы перелистываются сами, и вы чувствуете, что кто-то ещё здесь. Кто-то, кого вы не видите.",
                    }
                },
                {
                    "text": "?? В центре лаборатории стоит портал. Он мерцает. На стене висит записка: «Портал откроется тому, кто верит в него».",
                    "options": [
                        {"text": "Войду без раздумий", "soft": False},
                        {"text": "Изучу устройство портала", "soft": True},
                        {"text": "Спрошу напарника, что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Портал вспыхивает, и вы делаете шаг. Земля уходит из-под ног.",
                        "soft": "Гул стихает, портал гаснет, и ничего не происходит. Пока. Вы чувствуете, что он просто ждёт.",
                        "mixed": "Из портала доносится голос. Он зовёт вас. Тихо, но настойчиво.",
                    }
                },
                {
                    "text": "??? Из портала звучит странный голос. Он говорит на языке, которого вы не знаете, но почему-то понимаете каждое слово.",
                    "options": [
                        {"text": "Прислушаюсь", "soft": True},
                        {"text": "Отвернусь — это ловушка", "soft": False},
                        {"text": "Отвечу", "soft": False},
                    ],
                    "bridges": {
                        "same": "Голос замолкает, и портал открывается. Без вспышки, без звука. Просто открывается.",
                        "soft": "Голос смеётся, и в его смехе слышится что-то человеческое. «Ты не готов», — говорит он.",
                        "mixed": "Голос говорит одно слово: «Войди». И замолкает. Навсегда.",
                    }
                },
            ]
        },
        {
            "name": "?? Странное звёздное небо",
            "intro": "Вы выходите наружу, и первое, что замечаете — небо. Оно не такое, как должно быть. Звёзды двигаются, складываются в узоры, перестраиваются, будто пишут что-то. И вы стоите на земле, глядя вверх, не в силах отвести взгляд.",
            "questions": [
                {
                    "text": "?? Над вами — странное звёздное небо. Звёзды двигаются, складываются в узоры, и вы понимаете: такого не бывает.",
                    "options": [
                        {"text": "Любуюсь — такого я ещё не видел", "soft": True},
                        {"text": "Изучаю — здесь есть закономерность", "soft": False},
                        {"text": "Пытаюсь найти что-то знакомое в незнакомом небе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Звёзды выстраиваются в линию, и она указывает путь. Вам. Именно вам.",
                        "soft": "Небо не двигается. Вы просто стоите, и время останавливается вместе с вами.",
                        "mixed": "Одна звезда падает, и она падает прямо на вас. Но вы успеваете отойти.",
                    }
                },
                {
                    "text": "?? Под небом стоят две статуи. Одна — с вашим лицом, другая — с лицом напарника. Под ними надпись: «Одна должна уцелеть, другая пасть».",
                    "options": [
                        {"text": "Сломаю свою", "soft": True},
                        {"text": "Сломаю статую напарника", "soft": False},
                        {"text": "Пройду мимо", "soft": True},
                    ],
                    "bridges": {
                        "same": "Статуи рушатся одновременно, и осколки разлетаются по траве. Вы не смотрите друг на друга.",
                        "soft": "Статуи остаются, и надпись исчезает сама. Будто её и не было.",
                        "mixed": "Одна статуя улыбается, другая плачет. И вы не знаете, какая из них — чья.",
                    }
                },
                {
                    "text": "?? Третья статуя — без лица. Она говорит: «Оставь здесь одного. И уйдёшь свободным».",
                    "options": [
                        {"text": "Оставлю себя", "soft": True},
                        {"text": "Оставлю напарника", "soft": False},
                        {"text": "Уйду вместе с напарником", "soft": True},
                    ],
                    "bridges": {
                        "same": "Статуя рассыпается, и наступает тишина. Такая, что слышно, как бьётся сердце.",
                        "soft": "Статуя замолкает, и ничего не происходит. Ничего вообще.",
                        "mixed": "Статуя говорит одно слово: «Поздно». И вы понимаете, что она права.",
                    }
                },
                {
                    "text": "?? Вы находите зеркало. Оно показывает вас — но не такими, какие вы есть, а такими, какими вы себя видите.",
                    "options": [
                        {"text": "Посмотрю внимательно", "soft": False},
                        {"text": "Отвернусь", "soft": True},
                        {"text": "Разобью зеркало", "soft": False},
                    ],
                    "bridges": {
                        "same": "Зеркало трескается, и осколки падают на землю. Медленно, будто нехотя.",
                        "soft": "Вы не смотрите, и зеркало гаснет само, без вашего участия.",
                        "mixed": "Отражение улыбается. Оно знает что-то, чего не знаете вы. И не скажет.",
                    }
                },
            ]
        },
        {
            "name": "?? Зиккурат",
            "intro": "Небо возвращается в нормальное состояние, и перед вами возникает зиккурат — древний, огромный, ступенчатый, уходящий в облака. На вершине — пустой трон. Голос сверху говорит: «Займи моё место. Ты достоин».",
            "questions": [
                {
                    "text": "?? Перед вами зиккурат, а на его вершине — пустой трон. Голос сверху говорит: «Займи моё место. Ты достоин».",
                    "options": [
                        {"text": "Поднимусь на трон", "soft": False},
                        {"text": "Откажусь", "soft": True},
                        {"text": "Обойду зиккурат — поищу другой вход", "soft": True},
                    ],
                    "bridges": {
                        "same": "Трон исчезает, и зиккурат начинает рушиться. Медленно, ступень за ступенью.",
                        "soft": "Голос молчит, и наступает тишина. Вы стоите у подножия. И ждёте.",
                        "mixed": "Трон ждёт. Он не отпустит вас. И вы это чувствуете.",
                    }
                },
                {
                    "text": "?? Внутри зиккурата — зал зеркал. В каждом — ваше отражение, но каждое выглядит иначе. Одно улыбается, другое хмурится, третье плачет.",
                    "options": [
                        {"text": "Зайду внутрь", "soft": False},
                        {"text": "Пройду мимо", "soft": True},
                        {"text": "Окликну отражения — вдруг ответят", "soft": False},
                    ],
                    "bridges": {
                        "same": "Зеркала гаснут, и вы оказываетесь на другой стороне. Не помня, как там очутились.",
                        "soft": "Зеркала поют. Песня знакомая, но вы не можете вспомнить, откуда её знаете.",
                        "mixed": "Одно зеркало трескается, и из него выходит рука. Она тянется к вам.",
                    }
                },
                {
                    "text": "?? Из темноты звучит голос: «Ты — ложный идол. Ты не тот, кем себя считаешь. Уходи, пока можешь».",
                    "options": [
                        {"text": "Соглашусь — и уйду", "soft": True},
                        {"text": "Спорю — и останусь", "soft": False},
                        {"text": "Засмеюсь — это пустые слова", "soft": False},
                    ],
                    "bridges": {
                        "same": "Голос замолкает, и тьма расступается. Стены зиккурата начинают дрожать. Медленно, как при землетрясении.",
                        "soft": "Голос смеётся и спрашивает: «Ты уверен в этом?» Камень под ногами трескается. Трещины растут.",
                        "mixed": "Голос говорит: «Хорошо. Иди». Но идти уже некуда — выход заваливает камнями.",
                    }
                },
                {
                    "text": "?? Зиккурат рушится. Камни падают со всех сторон, ступени осыпаются. В стене — трещина, через которую видно небо. У вас есть один момент, чтобы выбрать, как выбраться.",
                    "options": [
                        {"text": "Побегу к трещине — выберусь через неё", "soft": True},
                        {"text": "Попробую найти другой выход — вглубь", "soft": False},
                        {"text": "Схвачу напарника и прыгну в трещину вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вы бежите к трещине, и стена рушится за спиной. Вы выбираетесь наружу. Зиккурат обращается в пыль. Только камни и тишина.",
                        "soft": "Вы бежите вглубь, но там — тупик. Стены смыкаются. Вы успеваете найти боковой проход — узкий, но спасительный. И выбираетесь. Зиккурат остаётся позади, наполовину разрушенный.",
                        "mixed": "Вы хватаете напарника и прыгаете. Оба вылетаете через трещину, падаете на камни. Зиккурат рушится целиком. От него остаётся только воронка.",
                    }
                },
            ]
        },
    ],
    "flag_question": 1,
    "flag_options": ["Войду без раздумий", "Изучу устройство портала", "Спрошу напарника, что он думает"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Зиккурат знает: ты бросился в неизвестное. Это смелость. Или глупость."},
        "1": {"target_question": 7, "add_text": "Зиккурат знает: ты изучал, а не прыгал. Это мудрость. Или страх."},
        "2": {"target_question": 7, "add_text": "Зиккурат знает: ты не решил сам. Но не один. Это тоже важно."},
    }
}

DUNGEONS["underwater"] = {
    "name": "?? Подводная сокровищница героев",
    "phases": [
        {
            "name": "??? Пещера тысячи глубин",
            "intro": "Пещера встречает вас холодом и запахом соли. Внизу — вода. Она чёрная, но светится изнутри. На стене вырезана надпись: «Тот, кто войдёт — не выйдет прежним».",
            "questions": [
                {
                    "text": "??? Пещера уходит вниз, к воде. Она чёрная, но светится. На стене вырезана надпись: «Тот, кто войдёт — не выйдет прежним».",
                    "options": [
                        {"text": "Войду без раздумий", "soft": False},
                        {"text": "Осмотрю пещеру — поищу другой вход", "soft": True},
                        {"text": "Спрошу напарника, что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вода расступается сама, и вы идёте вниз. По дну, которого нет.",
                        "soft": "Надпись стирается, и вода успокаивается. Ждёт.",
                        "mixed": "Из воды выходит фигура, но она молчит. Она просто смотрит на вас.",
                    }
                },
                {
                    "text": "?? На дне лежит ракушка. Она шепчет вашим голосом: «Верни меня домой».",
                    "options": [
                        {"text": "Возьму её", "soft": True},
                        {"text": "Оставлю — это ловушка", "soft": False},
                        {"text": "Спрошу, где её дом", "soft": False},
                    ],
                    "bridges": {
                        "same": "Ракушка замолкает, и вы идёте дальше. Тишина.",
                        "soft": "Она плачет, и вода вокруг становится солёной. Солонее, чем была.",
                        "mixed": "Она смеётся. «Ты уже дома», — говорит она. И вы не понимаете, что она имеет в виду.",
                    }
                },
                {
                    "text": "?? Перед вами — утопленник. Он не мёртв. Он говорит: «Помоги мне вернуться».",
                    "options": [
                        {"text": "Помогу", "soft": True},
                        {"text": "Откажусь — это опасно", "soft": False},
                        {"text": "Спрошу, что он оставил наверху", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он исчезает, и вода становится чище. Намного чище.",
                        "soft": "Он кивает. «Я подожду здесь». И садится обратно на дно.",
                        "mixed": "Он говорит: «Ты тоже утонешь». И замолкает. А вы идёте дальше.",
                    }
                },
            ]
        },
        {
            "name": "?? Водопад Желаний",
            "intro": "Вы выходите к водопаду. Он течёт вверх — не вниз, а вверх, нарушая все законы мира. Над водопадом висит надпись: «Загадай одно. Но помни: желания сбываются».",
            "questions": [
                {
                    "text": "?? Водопад течёт вверх. Над ним висит надпись: «Загадай одно. Но помни: желания сбываются».",
                    "options": [
                        {"text": "Загадаю что-то для себя", "soft": False},
                        {"text": "Загадаю что-то для напарника", "soft": True},
                        {"text": "Не буду загадывать", "soft": True},
                    ],
                    "bridges": {
                        "same": "Водопад замирает, и желание принято. Вы чувствуете это.",
                        "soft": "Вода звенит, будто слушает. И ждёт.",
                        "mixed": "Водопад смеётся. «Все так говорят», — говорит он. И продолжает течь вверх.",
                    }
                },
                {
                    "text": "?? Стая рыб окружает вас. Они не нападают. Они поют. Песня знакомая, но вы не помните, откуда.",
                    "options": [
                        {"text": "Подпою", "soft": True},
                        {"text": "Заткну уши", "soft": False},
                        {"text": "Окликну их — вдруг ответят", "soft": False},
                    ],
                    "bridges": {
                        "same": "Рыбы исчезают, и песня остаётся в голове. Надолго.",
                        "soft": "Вы поёте, и песня обрывается. На середине.",
                        "mixed": "Одна рыба остаётся. Она смотрит на вас. Долго. Не уплывает.",
                    }
                },
                {
                    "text": "?? Вы находите сундук. Он заперт, ключа нет, рядом — только камни. На крышке выцарапано: «Откроется тому, кто не боится потерять».",
                    "options": [
                        {"text": "Сломаю камнем", "soft": False},
                        {"text": "Попробую вскрыть отмычкой — а потом откроем вместе", "soft": True},
                        {"text": "Оставлю — не хочу терять", "soft": True},
                    ],
                    "bridges": {
                        "same": "Сундук трескается, и внутри — пусто. Но вы чувствуете, что что-то изменилось. В вас.",
                        "soft": "Замок поддаётся, и внутри — старая монета. Ничего ценного, но вы её берёте.",
                        "mixed": "Сундук не открывается, и надпись меняется на другую: «Ты боишься».",
                    }
                },
                {
                    "text": "?? Течение подхватывает вас и уносит вглубь. Вода холодная. Ледяная.",
                    "options": [
                        {"text": "Поплыву к берегу — вытащу напарника", "soft": True},
                        {"text": "Поплыву сам", "soft": False},
                        {"text": "Нырну вглубь — посмотрю, что там", "soft": False},
                    ],
                    "bridges": {
                        "same": "Течение стихает, и берег оказывается близко. Ближе, чем вы думали.",
                        "soft": "Вы на берегу. Оба. Мокрые, но живые.",
                        "mixed": "Течение сильнее, и кто-то остаётся в воде. Вы не знаете кто.",
                    }
                },
            ]
        },
        {
            "name": "?? Сокровищница героев",
            "intro": "Вы входите в зал. На стенах висят портреты героев — суровых, усталых, но с огнём в глазах. В центре зала — их сокровища. Голос говорит: «Возьми одно. Но помни: каждое — чья-то жизнь».",
            "questions": [
                {
                    "text": "?? На стенах — портреты героев. В центре — сокровища. Голос говорит: «Возьми одно. Но помни: каждое — чья-то жизнь».",
                    "options": [
                        {"text": "Возьму", "soft": False},
                        {"text": "Не возьму ничего", "soft": True},
                        {"text": "Рассмотрю портреты — кто они?", "soft": True},
                    ],
                    "bridges": {
                        "same": "Сокровища тускнеют, и свет в зале гаснет. Медленно, как в театре.",
                        "soft": "Портреты кивают. «Достойно», — говорит один из них. Голосом, которого нет.",
                        "mixed": "Одно сокровище светится ярче остальных. Оно ждёт, что вы возьмёте именно его.",
                    }
                },
                {
                    "text": "??? Меч героя говорит: «Возьми меня. Я помню всех, кто меня держал».",
                    "options": [
                        {"text": "Возьму", "soft": False},
                        {"text": "Откажусь", "soft": True},
                        {"text": "Спрошу, кого он помнит", "soft": False},
                    ],
                    "bridges": {
                        "same": "Меч замолкает, будто не привык к отказам. Или к согласию.",
                        "soft": "Меч падает, и звон идёт по залу. Долго. Очень долго.",
                        "mixed": "Меч говорит: «Ты будешь последним». И замолкает. А вы стоите.",
                    }
                },
                {
                    "text": "?? Алмаз говорит: «Я — память. Возьми меня — и не забудешь ничего».",
                    "options": [
                        {"text": "Возьму", "soft": False},
                        {"text": "Откажусь — я хочу забыть", "soft": True},
                        {"text": "Спрошу, что я забыл", "soft": True},
                    ],
                    "bridges": {
                        "same": "Алмаз гаснет, и он не понимает. Память — это дар. Разве нет?",
                        "soft": "Алмаз рассыпается, и память остаётся с вами. Вся. До последней секунды.",
                        "mixed": "Алмаз показывает вам прошлое. Всё сразу. И вы закрываете глаза.",
                    }
                },
                {
                    "text": "?? Вы выходите из пещеры. На руках — пыль. Напарник поворачивается и спрашивает: «Что ты взял?»",
                    "options": [
                        {"text": "Расскажу правду", "soft": True},
                        {"text": "Совру", "soft": False},
                        {"text": "Скажу: «Ничего»", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает и говорит: «Я тоже». И вы идёте дальше. Молча.",
                        "soft": "Он молчит, потом говорит: «Спасибо». И это — правда.",
                        "mixed": "Он говорит: «Врёшь». И улыбается. Впервые за всё время.",
                    }
                },
            ]
        },
    ],
    "flag_question": 2,
    "flag_options": ["Помогу", "Откажусь — это опасно", "Спрошу, что он оставил наверху"],
    "flag_effects": {
        "0": {"target_question": 10, "add_text": "Призрак говорит: «Ты помог ему. Он обрёл покой. Спасибо»."},
        "1": {"target_question": 10, "add_text": "Призрак говорит: «Ты прошёл мимо. Я не осуждаю. Но он ждал»."},
        "2": {"target_question": 10, "add_text": "Призрак говорит: «Ты хотел знать, что он оставил. Это честно. Хотя и не милосердно»."},
    }
}

DUNGEONS["coast"] = {
    "name": "??? Скалистое побережье",
    "phases": [
        {
            "name": "?? Маяк Одиночества",
            "intro": "Вы выходите к маяку. Он стоит на скале, высокий и старый, и свет его разрезает темноту — настойчиво, будто зовёт. Ступени вырублены прямо в камне. А у подножия кто-то оставил конверт.",
            "questions": [
                {
                    "text": "?? Вы поднимаете конверт. Внутри — записка: «Я ушёл. Свет оставил для тебя. Поднимайся, если не боишься».",
                    "options": [
                        {"text": "Поднимусь по ступеням", "soft": False},
                        {"text": "Останусь у подножия — осмотрюсь сначала", "soft": True},
                        {"text": "Позову напарника — поднимемся вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Ступени крутые, но крепкие. Свет сверху становится ярче — будто вас ждут.",
                        "soft": "Вы осматриваетесь, и находите ещё одну записку. Слова на ней стёрлись. Осталось только «…бойся».",
                        "mixed": "Вы слышите шаги наверху. Кто-то ходит. Но дверь заперта изнутри.",
                    }
                },
                {
                    "text": "?? На вершине маяка сидит старый смотритель. Он слеп. Он говорит: «Свет — это ложь. Лучше примкнуть ко тьме».",
                    "options": [
                        {"text": "Соглашусь с ним", "soft": True},
                        {"text": "Возражу — свет важен", "soft": False},
                        {"text": "Спрошу, что он видел во тьме", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Наконец-то кто-то понял». И закрывает глаза.",
                        "soft": "Он молчит и смотрит в окно. Хотя слеп. Хотя не может видеть.",
                        "mixed": "Он говорит: «Ты узнаешь. Скоро». И замолкает. Навсегда.",
                    }
                },
                {
                    "text": "??? У берега — какое-то движение. Что-то шевелится между камней. Медленно. Настойчиво.",
                    "options": [
                        {"text": "Подойду — посмотрю", "soft": False},
                        {"text": "Понаблюдаю издалека", "soft": True},
                        {"text": "Крикну — кто там?", "soft": False},
                    ],
                    "bridges": {
                        "same": "Движение стихает, и остаются только волны. Спокойные. Обманчиво спокойные.",
                        "soft": "Из-за камня выходит тюлень. Он смотрит на вас. Долго. И уходит в воду.",
                        "mixed": "Тень скользит вдоль берега и исчезает. Вы не успеваете её разглядеть.",
                    }
                },
            ]
        },
        {
            "name": "?? Берег Солнечных лучей",
            "intro": "Вы спускаетесь на берег, и начинается рассвет. Берег становится золотым, вода тёплой. Всё слишком красиво — так красиво, что становится не по себе.",
            "questions": [
                {
                    "text": "?? Рассвет. Берег золотой, вода тёплая, воздух мягкий. Всё слишком красиво, чтобы быть правдой.",
                    "options": [
                        {"text": "Останусь здесь — тут спокойно", "soft": True},
                        {"text": "Пойду дальше — что-то здесь не так", "soft": False},
                        {"text": "Искупаюсь в тёплой воде", "soft": True},
                    ],
                    "bridges": {
                        "same": "Солнце поднимается, и вода становится прозрачной. Настолько, что видно дно.",
                        "soft": "Время останавливается, и вы стоите. Просто стоите. И дышите.",
                        "mixed": "Вода отступает, открывая тропу. Тропу, которой минуту назад не было.",
                    }
                },
                {
                    "text": "?? На берегу лежат ракушки. В одной из них — голос. Он зовёт по имени.",
                    "options": [
                        {"text": "Открою ракушку", "soft": False},
                        {"text": "Отвернусь — это ложь", "soft": True},
                        {"text": "Спрошу напарника, слышит ли он", "soft": True},
                    ],
                    "bridges": {
                        "same": "Ракушка замолкает, и голос исчезает. Навсегда.",
                        "soft": "Ракушка рассыпается, и песок уносит её. Медленно, как время.",
                        "mixed": "Голос говорит: «Ты уже слышал это раньше». И вы понимаете, что это правда.",
                    }
                },
                {
                    "text": "? На берегу стоит старый корабль. Он цел, паруса на месте, но команды нет. И тишина вокруг него особая.",
                    "options": [
                        {"text": "Поднимусь на борт", "soft": False},
                        {"text": "Останусь на берегу", "soft": True},
                        {"text": "Обыщу берег рядом с кораблём", "soft": True},
                    ],
                    "bridges": {
                        "same": "Палуба пуста, но на столе лежит карта. Свежая, будто её только что нарисовали.",
                        "soft": "Корабль скрипит, и вы понимаете — он ждёт. Именно вас.",
                        "mixed": "Из трюма доносится пение. Тихий голос. Он поёт колыбельную.",
                    }
                },
                {
                    "text": "?? Слышен гром, тучи сгущаются, надвигается буря. Она идёт быстро, слишком быстро.",
                    "options": [
                        {"text": "Спрячусь в укрытие — пережду", "soft": True},
                        {"text": "Останусь на берегу — интересно посмотреть", "soft": False},
                        {"text": "Побегу вдоль берега — поищу укрытие подальше", "soft": False},
                    ],
                    "bridges": {
                        "same": "Молния бьёт в скалы, и свет ослепляет. На секунду вы ничего не видите.",
                        "soft": "Дождь стучит по камням, и волны поднимаются всё выше. И выше.",
                        "mixed": "Ветер рвёт паруса, и буря оказывается сильнее, чем вы думали.",
                    }
                },
            ]
        },
        {
            "name": "?? Корабль Орочьих налётчиков",
            "intro": "К берегу причаливает корабль. Это судно орков — грубое, крепкое, пахнущее дымом и потом. Орки спускаются на берег и начинают окружать вас.",
            "questions": [
                {
                    "text": "?? К берегу причаливает корабль орков, и они начинают окружать вас. Молча. С оружием наготове.",
                    "options": [
                        {"text": "Обнажу оружие", "soft": False},
                        {"text": "Останусь на месте — пусть подойдут", "soft": True},
                        {"text": "Попробую заговорить", "soft": True},
                    ],
                    "bridges": {
                        "same": "Орки останавливаются, и их вождь выходит вперёд. Он смотрит на вас. Долго.",
                        "soft": "Орки окружают, но не нападают. Пока не нападают.",
                        "mixed": "Вождь смеётся. «Смельчаки», — говорит он. И это звучит почти как уважение.",
                    }
                },
                {
                    "text": "?? Орки не тронут вас, если вы пропустите их дальше. Вождь ждёт ответа.",
                    "options": [
                        {"text": "Пропущу", "soft": True},
                        {"text": "Откажусь", "soft": False},
                        {"text": "Спрошу, куда они идут", "soft": False},
                    ],
                    "bridges": {
                        "same": "Орки идут мимо, не оглядываясь. Будто вас и нет.",
                        "soft": "Вождь кивает. «Мудро», — говорит он. И уходит.",
                        "mixed": "Орки замирают и ждут ответа. Долго. Слишком долго.",
                    }
                },
                {
                    "text": "??? Сильнейший из орков хочет с вами сразиться в дуэли. Он стоит и ждёт, кто выйдет.",
                    "options": [
                        {"text": "Я", "soft": False},
                        {"text": "Напарник", "soft": False},
                        {"text": "Откажемся оба", "soft": True},
                    ],
                    "bridges": {
                        "same": "Орк кланяется, и дуэль начинается. Без злобы. По-честному.",
                        "soft": "Орк смеётся. «Трусы. Но живые». И уходит.",
                        "mixed": "Орк выбирает сам и указывает на одного из вас. Пальцем. Молча.",
                    }
                },
                {
                    "text": "?? Орки вдруг убегают на свой корабль. А позади вас что-то приближается. С ужасно мощной аурой.",
                    "options": [
                        {"text": "Обернусь", "soft": False},
                        {"text": "Побегу к маяку", "soft": False},
                        {"text": "Замру на месте", "soft": True},
                    ],
                    "bridges": {
                        "same": "Тьма накрывает берег, но вы живы. Непонятно как, но живы.",
                        "soft": "Аура стихает, и ничего не происходит. Совсем ничего.",
                        "mixed": "Позади — тишина. Слишком тихая, чтобы быть настоящей.",
                    }
                },
            ]
        },
    ],
    "flag_question": 1,
    "flag_options": ["Соглашусь с ним", "Возражу — свет важен", "Спрошу, что он видел во тьме"],
    "flag_effects": {
        "0": {"target_question": 10, "add_text": "Грозная сила шепчет: «Ты принял тьму ещё тогда. И сейчас принимаешь. Ты готов»."},
        "1": {"target_question": 10, "add_text": "Грозная сила шепчет: «Ты спорил. Значит, есть за что бороться. Живи»."},
        "2": {"target_question": 10, "add_text": "Грозная сила шепчет: «Ты хотел знать. Теперь знаешь. Уходи»."},
    }
}

DUNGEONS["steam"] = {
    "name": "?? Паровое подземелье",
    "phases": [
        {
            "name": "?? Паровые тоннели",
            "intro": "Вход в подземелье — старая чугунная дверь. Она приоткрыта, и из щели валит пар, тёплый и влажный. Изнутри доносится ритмичное гудение, будто там работает огромное сердце. Люди отсюда не возвращаются.",
            "questions": [
                {
                    "text": "?? Вы спускаетесь в тоннель. Механизмы вокруг гудят, трубы шипят, и из темноты доносится странный звук — будто кто-то дышит.",
                    "options": [
                        {"text": "Пойду на звук", "soft": False},
                        {"text": "Осмотрю механизмы — что это?", "soft": True},
                        {"text": "Останусь у входа — подожду", "soft": True},
                    ],
                    "bridges": {
                        "same": "Тоннель уходит вглубь. Чем дальше, тем громче гудение. И тем сильнее запах пара.",
                        "soft": "Механизмы выглядят старыми, но работают. Кто-то их обслуживает. И этот кто-то — рядом.",
                        "mixed": "Вы стоите у входа, и пар начинает сгущаться вокруг вас. Медленно, как туман.",
                    }
                },
                {
                    "text": "?? Вы находите комнату, полную устройств. Из одной трубки валит пар. Рядом — брошенные вещи и записи предыдущей группы. Последняя строка: «Я больше не вернусь. Здесь слишком хорошо».",
                    "options": [
                        {"text": "Прочитаю дневник с начала", "soft": False},
                        {"text": "Осмотрю устройства — что они делают?", "soft": True},
                        {"text": "Закрою дверь и пойду дальше", "soft": True},
                    ],
                    "bridges": {
                        "same": "Дневник обрывается. Дальше — пустые страницы. Много пустых страниц.",
                        "soft": "Устройства шипят, и в голове начинают появляться образы. Приятные. Слишком приятные.",
                        "mixed": "Вы закрываете дверь, но пар уже пробрался в лёгкие. На секунду вы видите дом. Которого нет.",
                    }
                },
                {
                    "text": "?? Из глубины тоннеля доносится голос. Он зовёт вас по имени. Тихий. Знакомый.",
                    "options": [
                        {"text": "Пойду на голос", "soft": False},
                        {"text": "Остановлюсь — это может быть ловушка", "soft": True},
                        {"text": "Позову напарника — пойдём вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Голос замолкает, и вы идёте дальше. Один. В тишине.",
                        "soft": "Вы стоите, и голос повторяется. Настойчивее. Но вы не двигаетесь.",
                        "mixed": "Вы зовёте напарника, и голос стихает. Будто испугался.",
                    }
                },
            ]
        },
        {
            "name": "?? Загадочное метро",
            "intro": "Тоннель заканчивается, и вы выходите на платформу. Настоящее метро — но заброшенное. Рельсы блестят, будто по ним недавно ходили поезда. На стенах — старые плакаты, на которых изображены счастливые люди. И все они улыбаются одинаково.",
            "questions": [
                {
                    "text": "?? На путях стоит поезд. Он не двигается, но из труб валит пар. Двери открыты. Внутри — темно.",
                    "options": [
                        {"text": "Войду в вагон", "soft": False},
                        {"text": "Осмотрю поезд снаружи", "soft": True},
                        {"text": "Пойду по платформе дальше", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вагон пахнет домом. Не вашим, но приятным. Тёплым. И вы садитесь, не помня как.",
                        "soft": "Поезд выглядит целым, но нигде нет ни номера, ни названия станции. Ничего, что указывало бы на маршрут.",
                        "mixed": "Вы идёте по платформе, и поезд трогается. Медленно. За вашей спиной.",
                    }
                },
                {
                    "text": "?? Из вагона доносится музыка. Тихая, знакомая. Кто-то поёт колыбельную, и вы понимаете, что знаете эту песню.",
                    "options": [
                        {"text": "Войду — посмотрю, кто поёт", "soft": False},
                        {"text": "Отвернусь — не хочу знать", "soft": True},
                        {"text": "Прислушаюсь — может, вспомню", "soft": False},
                    ],
                    "bridges": {
                        "same": "Вы входите, и музыка стихает. В вагоне пусто. Но кто-то только что пел.",
                        "soft": "Вы отворачиваетесь, и песня обрывается. На середине. Будто певец обиделся.",
                        "mixed": "Вы слушаете, и в памяти всплывает что-то. Детство. Которого не было.",
                    }
                },
                {
                    "text": "?? На платформе — зеркало. В нём вы видите себя, но не такого, какой вы есть. А такого, каким мечтали стать. И отражение улыбается.",
                    "options": [
                        {"text": "Посмотрю внимательно", "soft": False},
                        {"text": "Отвернусь — это обман", "soft": True},
                        {"text": "Разобью зеркало", "soft": False},
                    ],
                    "bridges": {
                        "same": "Отражение поднимает руку. Вы тоже. Но с задержкой. Или это ваша рука двигается не сразу?",
                        "soft": "Вы отворачиваетесь, и зеркало гаснет. Но образ остаётся в голове. Надолго.",
                        "mixed": "Зеркало трескается, и в трещинах вы видите другой мир. Идеальный. И он манит.",
                    }
                },
                {
                    "text": "?? Поезд начинает двигаться. Медленно уходит в тоннель. Если не прыгнуть сейчас — не узнаете, что там. Но обратно вернуться будет нельзя.",
                    "options": [
                        {"text": "Прыгну в последний вагон", "soft": False},
                        {"text": "Останусь на платформе", "soft": True},
                        {"text": "Спрошу напарника — что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вагон качается, и вы едете. Куда — неизвестно. Но почему-то не страшно.",
                        "soft": "Поезд уходит без вас. Платформа пуста. И это правильно. Вы это чувствуете.",
                        "mixed": "Вы спрашиваете, и поезд останавливается. Будто ждёт вашего решения.",
                    }
                },
            ]
        },
        {
            "name": "?? Парящие платформы",
            "intro": "Тоннель открывается в огромный зал. Пол здесь — не пол, а парящие платформы, висящие в воздухе. В центре — пульт, окружённый устройствами, из которых валит густой пар. За пультом стоит фигура в плаще. Она не оборачивается. Но вы знаете: она ждала вас. Это — Творец.",
            "questions": [
                {
                    "text": "?? Творец стоит спиной. Он говорит: «Я знал, что вы придёте. Все приходят. Хотите увидеть свой идеальный мир?»",
                    "options": [
                        {"text": "Соглашусь — хочу", "soft": False},
                        {"text": "Откажусь — это ложь", "soft": True},
                        {"text": "Спрошу, что он имеет в виду", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он оборачивается. Его лицо скрыто под капюшоном, но вы чувствуете — он улыбается.",
                        "soft": "Он смеётся, и смех эхом отражается от стен. «Все так говорят», — говорит он.",
                        "mixed": "Он поднимает руку, и пар начинает клубиться вокруг вас. Гуще. Теплее.",
                    }
                },
                {
                    "text": "?? Творец показывает вам видение. В нём — вы, счастливые, в мире, где всё идеально. Нет боли, нет страха, нет потерь. Он говорит: «Останьтесь здесь. Навсегда».",
                    "options": [
                        {"text": "Останусь — здесь хорошо", "soft": False},
                        {"text": "Откажусь — это не настоящее", "soft": True},
                        {"text": "Присмотрюсь — нет ли подвоха в деталях", "soft": False},
                    ],
                    "bridges": {
                        "same": "Видение меркнет. Творец стоит перед вами. Его руки сжаты в кулаки.",
                        "soft": "Он не ожидал отказа. Пар вокруг начинает дрожать. Устройства гудят громче.",
                        "mixed": "Вы всматриваетесь, и находите трещину в идеальном мире. Она растёт. Творец замечает.",
                    }
                },
                {
                    "text": "?? Творец говорит: «Вы не уйдёте. Либо остаётесь в иллюзии, либо остаётесь здесь навсегда — в стенах подземелья. Выбирайте».",
                    "options": [
                        {"text": "Соглашусь остаться в иллюзии", "soft": False},
                        {"text": "Откажусь и буду искать выход", "soft": True},
                        {"text": "Промолчу — пусть решает напарник", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он кивает. «Слово сказано». Устройства начинают светиться. Ярче и ярче.",
                        "soft": "Он смеётся. «Хорошо. Тогда я вас похороню здесь». Пар становится удушливым.",
                        "mixed": "Вы молчите, и Творец отступает на шаг. Он не ожидал, что вы будете решать вместе.",
                    }
                },
                {
                    "text": "?? Устройства гудят всё громче, пар заполняет зал. Творец поднимает руку — сейчас он нанесёт удар. У вас есть один момент, чтобы победить. Как поступите?",
                    "options": [
                        {"text": "Сосредоточусь — мысленно противостою иллюзии", "soft": True},
                        {"text": "Брошусь к пульту и сломаю его", "soft": False},
                        {"text": "Разверну трубы — направлю пар обратно на Творца", "soft": False},
                    ],
                    "bridges": {
                        "same": "Вы закрываете глаза и сосредотачиваетесь. Иллюзия трещит по швам, и устройства, не выдержав, начинают взрываться одно за другим. Творец кричит — но его голос тонет в грохоте. Подземелье рушится. Вы бежите к выходу. Выбираетесь — вдвоём.",
                        "soft": "Вы бросаетесь к пульту и бьёте по нему. Искры, дым, грохот. Творец падает. Устройства глохнут, но начинают рушиться. Вы хватаете напарника и бежите. Успеваете.",
                        "mixed": "Вы разворачиваете трубы, и пар идёт в лицо Творцу. Он захлёбывается своими же иллюзиями. Устройства взрываются, и подземелье рушится. Вы бежите. За спиной — огонь и пар.",
                    }
                },
            ]
        },
    ],
    "flag_question": 4,
    "flag_options": ["Войду — посмотрю, кто поёт", "Отвернусь — не хочу знать", "Прислушаюсь — может, вспомню"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Творец говорит: «Ты вошёл в мою музыку. Она теперь в тебе. Навсегда»."},
        "1": {"target_question": 7, "add_text": "Творец говорит: «Ты отказался от песни. Значит, ты сильнее, чем я думал»."},
        "2": {"target_question": 7, "add_text": "Творец говорит: «Ты слушал. Но не вошёл. Ты боишься мечты»."},
    }
}

DUNGEONS["city"] = {
    "name": "??? Загадочный город",
    "phases": [
        {
            "name": "?? Телепорт в летающий город",
            "intro": "На площади вашего города стоит странная арка. Она появилась сегодня утром. Внутри — мерцание, будто окно в другое место. Люди обходят её стороной. Но вы чувствуете: она зовёт именно вас.",
            "questions": [
                {
                    "text": "?? Вы входите в арку — и оказываетесь на площади. Незнакомой. Внизу — облака. Вы стоите в небе.",
                    "options": [
                        {"text": "Осмотрюсь — надо понять, где я", "soft": True},
                        {"text": "Сразу пойду вперёд — разберусь по ходу", "soft": False},
                        {"text": "Вернусь к арке — проверю, работает ли она", "soft": False},
                    ],
                    "bridges": {
                        "same": "Арка закрывается за спиной. Обратной дороги нет. Пока нет. Вы это чувствуете.",
                        "soft": "Площадь пуста. Но кто-то наблюдает. Вы не видите, кто. Но чувствуете взгляд.",
                        "mixed": "Арка гаснет. Вы остаётесь на площади. Один. В незнакомом городе.",
                    }
                },
                {
                    "text": "??? Дома вокруг высокие, из белого камня. Ни окон, ни дверей. Только стены. И тишина.",
                    "options": [
                        {"text": "Постучу в стену — вдруг откроется", "soft": False},
                        {"text": "Обойду город — поищу вход", "soft": True},
                        {"text": "Останусь на месте — подожду, что будет", "soft": True},
                    ],
                    "bridges": {
                        "same": "Стена не отвечает. Тишина становится гуще. И вы идёте дальше.",
                        "soft": "Вы находите переулок, ведущий вглубь. Он узкий, но проходимый.",
                        "mixed": "Вы стоите, и время тянется. Наконец, вдалеке появляется свет. Он зовёт.",
                    }
                },
                {
                    "text": "?? Из переулка выходит фигура. Высокая. В плаще. Она говорит: «Ты пришёл. Но ты ещё не готов».",
                    "options": [
                        {"text": "Спрошу, что она имеет в виду", "soft": False},
                        {"text": "Пойду дальше — не буду слушать", "soft": False},
                        {"text": "Позову напарника — решим вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Фигура исчезает. Слова остаются. «Ещё не готов». Вы не знаете, к чему.",
                        "soft": "Она смеётся и уходит. Вы идёте вперёд, не оглядываясь.",
                        "mixed": "Вы зовёте напарника, и фигура отступает. Она не ожидала, что вас двое.",
                    }
                },
            ]
        },
        {
            "name": "?? Врата загадок",
            "intro": "Улицы города ведут к огромным вратам. Они закрыты. На них вырезаны символы, которые вы не понимаете. Но они светятся. Медленно. Ритмично. Как сердце. Врата ждут ответа.",
            "questions": [
                {
                    "text": "?? Врата закрыты. Перед ними — чаша с водой. На чаше надпись: «Опусти руку — и увидишь, кто ты на самом деле».",
                    "options": [
                        {"text": "Опущу руку", "soft": False},
                        {"text": "Откажусь — не хочу знать", "soft": True},
                        {"text": "Загляну в воду — вдруг что-то видно", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вода чернеет. В ней — ваше отражение. Но оно не двигается вместе с вами.",
                        "soft": "Вы отворачиваетесь, и вода испаряется. Врата открываются сами. Без вашего участия.",
                        "mixed": "В воде появляется образ. Кто-то знакомый. Но вы не помните, кто.",
                    }
                },
                {
                    "text": "??? За вратами — длинный коридор. На стенах — фрески. На них изображены люди. Они входят в город. И больше не выходят.",
                    "options": [
                        {"text": "Рассмотрю фрески внимательно", "soft": True},
                        {"text": "Пройду мимо — это просто картины", "soft": False},
                        {"text": "Поищу на фресках себя", "soft": False},
                    ],
                    "bridges": {
                        "same": "На последней фреске — пустое место. Будто там должны быть вы. Но художник не успел.",
                        "soft": "Вы проходите мимо, и фрески гаснут. Одна за другой. Как свечи.",
                        "mixed": "Вы находите себя. Но не того, каким вы себя помните. Другого. И это пугает.",
                    }
                },
                {
                    "text": "?? В конце коридора — зеркало. Оно показывает не вас. Оно показывает город. Каким он был раньше. До того, как взлетел.",
                    "options": [
                        {"text": "Посмотрю — интересно", "soft": False},
                        {"text": "Отвернусь — прошлое не важно", "soft": True},
                        {"text": "Разобью зеркало", "soft": False},
                    ],
                    "bridges": {
                        "same": "Город на зеркале горит. Люди бегут. А потом — тишина. И он взлетает. Один.",
                        "soft": "Вы отворачиваетесь, и зеркало тускнеет. Но образ остаётся. В памяти.",
                        "mixed": "Зеркало трескается, и вы видите своё лицо. Оно старше. И печальнее.",
                    }
                },
                {
                    "text": "?? В коридоре — колокол. Он висит на цепи. Под ним надпись: «Ударишь — узнаешь правду. Не ударишь — останешься в покое».",
                    "options": [
                        {"text": "Ударю в колокол", "soft": False},
                        {"text": "Пройду мимо — покой важнее", "soft": True},
                        {"text": "Спрошу напарника — что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Колокол звенит. Долго. Очень долго. И вы слышите — в звоне есть слова.",
                        "soft": "Вы проходите мимо, и колокол замолкает сам. Будто обиделся.",
                        "mixed": "Вы спрашиваете, и колокол звенит дважды. Один раз — для вас. Один — для него.",
                    }
                },
            ]
        },
        {
            "name": "?? Площадь чудес",
            "intro": "Вы выходите на огромную площадь. В центре — фонтан. Но вместо воды — свет. Он струится вверх, к небу. Вокруг — люди. Много. Они улыбаются. И смотрят на вас. Все одновременно.",
            "questions": [
                {
                    "text": "?? Площадь полна людей. Они улыбаются. Все. Одинаково. И смотрят на вас. Молча.",
                    "options": [
                        {"text": "Подойду к ним", "soft": False},
                        {"text": "Останусь в стороне — понаблюдаю", "soft": True},
                        {"text": "Спрошу, кто они", "soft": False},
                    ],
                    "bridges": {
                        "same": "Они расступаются, пропуская вас к фонтану. Свет становится ярче.",
                        "soft": "Вы стоите, и они возвращаются к своим делам. Будто вас и не было.",
                        "mixed": "Вы спрашиваете, и один из них поворачивается. «Мы — те, кто остался». И замолкает.",
                    }
                },
                {
                    "text": "?? Из фонтана выходит фигура. Сияющая. Она говорит: «Ты можешь остаться здесь. Навсегда. Здесь нет боли. Нет страха. Нет потерь».",
                    "options": [
                        {"text": "Останусь — здесь хорошо", "soft": False},
                        {"text": "Откажусь — я хочу вернуться", "soft": True},
                        {"text": "Спрошу, что будет, если откажусь", "soft": False},
                    ],
                    "bridges": {
                        "same": "Фигура кивает. «Как хочешь». Свет тускнеет. Площадь становится обычной.",
                        "soft": "Фигура не ожидала отказа. Она отступает. И свет гаснет.",
                        "mixed": "Она смеётся. «Тогда ты останешься здесь силой». И поднимает руку.",
                    }
                },
                {
                    "text": "?? Фигура из фонтана говорит: «Я дам вам выбор. Либо вы забываете этот город навсегда. Либо помните — но не можете рассказать никому».",
                    "options": [
                        {"text": "Забуду — так проще", "soft": True},
                        {"text": "Буду помнить — даже в одиночестве", "soft": False},
                        {"text": "Промолчу — пусть решает напарник", "soft": True},
                    ],
                    "bridges": {
                        "same": "Она кивает. «Слово сказано». Свет тускнеет. Вы уходите. И не помните, куда.",
                        "soft": "Она смеётся. «Хорошо. Тогда несите эту ношу». И исчезает.",
                        "mixed": "Вы молчите, и фигура отступает. Она не ожидала, что вы решите вместе.",
                    }
                },
                {
                    "text": "?? Город рушится. Фигура кричит: «Вы не уйдёте!» Свет фонтана гаснет. И вы чувствуете, что проваливаетесь. Будто засыпаете.",
                    "options": [
                        {"text": "Закрою глаза — приму сон", "soft": True},
                        {"text": "Буду бороться — не хочу спать", "soft": False},
                        {"text": "Схвачу напарника — вместе проснёмся", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вы закрываете глаза, и город исчезает. Вы просыпаетесь на площади своего города. Арки нет. Будто и не было.",
                        "soft": "Вы боретесь, и сон отступает. Вы просыпаетесь. Но помните всё. Каждую деталь. И это — тяжело.",
                        "mixed": "Вы хватаете напарника, и вы просыпаетесь вдвоём. На той же площади. Арка исчезла. Но вы помните друг друга. И это реально.",
                    }
                },
            ]
        },
    ],
    "flag_question": 0,
    "flag_options": ["Осмотрюсь — надо понять, где я", "Сразу пойду вперёд — разберусь по ходу", "Вернусь к арке — проверю, работает ли она"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Город знает: ты не бросился в неизвестное. Это мудрость. Или страх."},
        "1": {"target_question": 7, "add_text": "Город знает: ты доверился неизвестному. Это смелость. Или глупость."},
        "2": {"target_question": 7, "add_text": "Город знает: ты хотел уйти. Но арка закрыта. И это — твой выбор."},
    }
}

DUNGEONS["volcano"] = {
    "name": "?? Вулкан волнений",
    "phases": [
        {
            "name": "?? Тропа на вершину вулкана",
            "intro": "Старый вулкан спал сотни лет. Но вчера из его вершины пошёл дым. Сегодня дым виден из города. Люди говорят разное — кто-то боится, кто-то смеётся. Но вы идёте. Лес у подножия густой, тропа едва видна, и с каждым шагом воздух становится теплее.",
            "questions": [
                {
                    "text": "?? Лес непроходимый — лианы, бурелом, камни. Тропа обрывается, и вам приходится пробираться наугад. Где-то впереди — вершина.",
                    "options": [
                        {"text": "Пойду напролом — через бурелом", "soft": False},
                        {"text": "Поищу обход — так безопаснее", "soft": True},
                        {"text": "Заберусь на дерево — осмотрюсь сверху", "soft": False},
                    ],
                    "bridges": {
                        "same": "Вы пробираетесь через завалы, и лес становится тише. Слишком тише. Будто наблюдает.",
                        "soft": "Обход находится, и вы идёте дальше по мягкой земле. Но кто-то идёт следом. Вы не видите, кто. Но слышите шаги.",
                        "mixed": "С дерева видно дым над вершиной. И ещё одну группу. Они идут быстрее вас.",
                    }
                },
                {
                    "text": "?? На поляне — другие приключенцы. Четверо. Они замечают вас и хмурятся. Один выходит вперёд: «Мы первые. Слава наша. Уходите».",
                    "options": [
                        {"text": "Отступлю — не хочу драки", "soft": True},
                        {"text": "Отвечу прямо: «Мы идём вместе или не идёт никто»", "soft": False},
                        {"text": "Обойду их молча — пусть идут своей дорогой", "soft": True},
                    ],
                    "bridges": {
                        "same": "Они смотрят на вас долго. Потом молча расходятся. Но один оборачивается. И смотрит вслед.",
                        "soft": "Они смеются, но пропускают. Вслед летит: «Не отставайте. Там будет жарко». И они уходят вперёд.",
                        "mixed": "Вы обходите их, и они не мешают. Но вы чувствуете: это не последняя встреча.",
                    }
                },
                {
                    "text": "?? Тропа снова сужается. Впереди — обрыв. Один неверный шаг — и вы полетите вниз. Соперники уже прошли здесь. Видны следы.",
                    "options": [
                        {"text": "Пойду первым — проверю", "soft": False},
                        {"text": "Пойдём рядом, шаг в шаг", "soft": True},
                        {"text": "Подожду — посмотрю, как пройдут другие", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вы проходите. Камень крошится под ногами, но держит. И вы идёте дальше.",
                        "soft": "Вы идёте медленно, и это спасает. Там, где вы прошли, земля осыпается за спиной.",
                        "mixed": "Вы ждёте, но никто не идёт. Только ветер. И вы идёте сами.",
                    }
                },
            ]
        },
        {
            "name": "?? Раскалённые уступы",
            "intro": "Вершина. Кратер. Из жерла идёт дым и тепло, как из открытой печи. Спуск крутой — уступы, трещины, обрывы. Где-то там, внизу, — то, что заставило вулкан проснуться. И вы спускаетесь.",
            "questions": [
                {
                    "text": "?? Жерло широкое, как колодец. Уступы скользкие от пепла. Один неверный шаг — и вы упадёте в темноту. Далеко.",
                    "options": [
                        {"text": "Спущусь по уступам — медленно", "soft": True},
                        {"text": "Спущусь по верёвке — быстрее", "soft": False},
                        {"text": "Поищу другой спуск — вдруг есть", "soft": False},
                    ],
                    "bridges": {
                        "same": "Уступы держат. Пар становится гуще. И вы слышите — внизу что-то дышит.",
                        "soft": "Верёвка натягивается, но держит. Вы спускаетесь быстро. Слишком быстро.",
                        "mixed": "Другого спуска нет. Только этот. И вы возвращаетесь к нему.",
                    }
                },
                {
                    "text": "?? Внезапно — обвал. Камни падают сверху. Вы прижимаетесь к стене. Нужно решить быстро.",
                    "options": [
                        {"text": "Прыгну вниз — на уступ ниже", "soft": False},
                        {"text": "Останусь на месте — камни пройдут", "soft": True},
                        {"text": "Спрячусь в трещине — пережду", "soft": True},
                    ],
                    "bridges": {
                        "same": "Камни падают мимо. Вы живы. Но уступ, на котором вы стояли, исчез.",
                        "soft": "Камни проходят стороной. Вы отряхиваетесь и идёте дальше.",
                        "mixed": "Трещина узкая. Вы едва влезаете. Камни бьют по стене рядом.",
                    }
                },
                {
                    "text": "??? На выступе — старый лагерь. Палатка порвана. Костёр погас. Рядом — записи. Последняя строка: «Оно говорит. Оно не спит. Оно ждёт ответа».",
                    "options": [
                        {"text": "Прочитаю записи до конца", "soft": False},
                        {"text": "Осмотрю лагерь — поищу ещё что-то", "soft": True},
                        {"text": "Оставлю всё и пойду дальше", "soft": True},
                    ],
                    "bridges": {
                        "same": "Дневник обрывается. Больше ничего. Только тишина. И тепло снизу.",
                        "soft": "Вы находите карту. На ней отмечено озеро внизу. И что-то ещё. Стёртое.",
                        "mixed": "Вы уходите, и записи остаются. Но слова в голове звучат снова. «Ждёт ответа».",
                    }
                },
                {
                    "text": "??? Спуск продолжается. Впереди — узкий карниз. Держаться не за что. Внизу — темнота. И жар.",
                    "options": [
                        {"text": "Пойду первым — проверю", "soft": False},
                        {"text": "Пойдём вместе, держась за стену", "soft": True},
                        {"text": "Отступлю — поищу другой путь", "soft": True},
                    ],
                    "bridges": {
                        "same": "Карниз держит. Вы проходите. Медленно. Осторожно. Молча.",
                        "soft": "Вы идёте вдвоём, и это помогает. Там, где один бы упал, двое проходят.",
                        "mixed": "Вы отступаете, и карниз рушится. Но вы живы. И идёте другим путём.",
                    }
                },
            ]
        },
        {
            "name": "?? Лавовое озеро",
            "intro": "Вы спускаетесь вниз, и перед вами открывается зал. Огромный. В центре — озеро лавы. Оно не бурлит. Оно спокойно. И в этом спокойствии — что-то живое. Из лавы поднимается фигура. Огненная. Высокая. Она смотрит на вас.",
            "questions": [
                {
                    "text": "?? Элементал поднимается из лавы. Он огромен. Его голос — как гул земли. Он говорит: «Вы пришли. Значит, мир ещё помнит обо мне».",
                    "options": [
                        {"text": "Спрошу, кто он", "soft": True},
                        {"text": "Промолчу — пусть говорит", "soft": True},
                        {"text": "Скажу прямо — мы пришли узнать, почему он проснулся", "soft": False},
                    ],
                    "bridges": {
                        "same": "Он смотрит на вас. Долго. И в его взгляде — усталость. Древняя. Как сам вулкан.",
                        "soft": "Он опускается в лаву. Медленно. «Я спал. Но мир стал громче. Я проснулся».",
                        "mixed": "Он говорит: «Ты не боишься. Это хорошо. Мне надоели те, кто боится».",
                    }
                },
                {
                    "text": "?? Элементал говорит: «Мир полон боли. Войн. Предательств. Я видел это тысячу лет. Зачем ему существовать?»",
                    "options": [
                        {"text": "Отвечу чувствами — расскажу о том, что видел хорошего", "soft": True},
                        {"text": "Отвечу доводами — приведу логические аргументы", "soft": False},
                        {"text": "Покажу ему нас — то, что мы вместе", "soft": True},
                    ],
                    "bridges": {
                        "same": "Он слушает. И в его огне что-то меняется. Тускнеет. Медленно.",
                        "soft": "Он качает головой. «Слова. Все говорят слова». Но он слушает. И это важно.",
                        "mixed": "Вы показываете ему себя, и он смотрит. Внимательнее, чем прежде.",
                    }
                },
                {
                    "text": "?? В зал врываются четверо. Те самые. Они уже здесь. Маг начинает чертить руны на полу. Лидер кричит: «Мы обрушим вулкан! Так безопаснее!»",
                    "options": [
                        {"text": "Попробую их остановить — ритуал убьёт Элементала", "soft": True},
                        {"text": "Отступлю — их не переубедить", "soft": False},
                        {"text": "Спрошу напарника — что он думает", "soft": True},
                    ],
                    "bridges": {
                        "same": "Лидер смотрит на вас. Долго. Потом говорит: «Значит, вы с ним. Тогда пеняйте на себя».",
                        "soft": "Они продолжают. Не слушают. Руны светятся ярче. Время идёт.",
                        "mixed": "Вы спрашиваете напарника, и лидер усмехается: «Совещайтесь. У вас минута».",
                    }
                },
                {
                    "text": "?? Руны горят. Ритуал почти завершён. Лава поднимается. Элементал ревёт от ярости. У вас есть один момент, чтобы выбрать, как спастись и что сделать.",
                    "options": [
                        {"text": "Разорву круг рун — рискую, но спасаю Элементала и город", "soft": True},
                        {"text": "Схвачу напарника и побегу к выходу — выживем, но вулкан взорвётся", "soft": False},
                        {"text": "Крикну Элементалу, чтобы он уходил из лавы — доверюсь ему", "soft": True},
                    ],
                    "bridges": {
                        "same": "Вы бросаетесь к рунам. Пальцы жжёт, но вы стираете одну за другой. Ритуал рвётся. Элементал смотрит на вас. И что-то в его взгляде меняется. Навсегда.",
                        "soft": "Вы бежите к выходу. За спиной — грохот, лава, крики. Вы выбираетесь. Живые. Но город внизу — под угрозой. И вы это знаете.",
                        "mixed": "Вы кричите Элементалу. Он слышит. И уходит из лавы — глубоко, туда, где его не достанут. Руны вспыхивают, но бьют в пустоту. Вы живы. Все живы. Чудом.",
                    }
                },
            ]
        },
    ],
    "flag_question": 1,
    "flag_options": ["Отступлю — не хочу драки", "Отвечу прямо: «Мы идём вместе или не идёт никто»", "Обойду их молча — пусть идут своей дорогой"],
    "flag_effects": {
        "0": {"target_question": 7, "add_text": "Элементал говорит: «Ты не стал драться. Мудро. Но славы ты не получишь»."},
        "1": {"target_question": 7, "add_text": "Элементал говорит: «Ты бросил им вызов. Это достойно. Даже если ты слаб»."},
        "2": {"target_question": 7, "add_text": "Элементал говорит: «Ты выбрал путь в обход. Хитро. И одиноко»."},
    }
}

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
