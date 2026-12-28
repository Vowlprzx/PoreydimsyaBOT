import re
from aiogram.types import Message

def contains_link(message: Message) -> bool:
    if message is None:
        return False

    # Проверка скрытых ссылок и упоминаний через entities
    if message.entities:
        for entity in message.entities:
            if entity.type in ("url", "text_link", "mention"):
                return True
                
    if message.caption_entities:
        for entity in message.caption_entities:
            if entity.type in ("url", "text_link", "mention"):
                return True

    # Проверка простого текста на наличие ссылок
    text = (message.text or message.caption or "").lower()
    
    if "http" in text or "www." in text or ".com" in text or ".ru" in text or "t.me/" in text or "@" in text:
        return True

    return False