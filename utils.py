import re
from aiogram.types import Message

def contains_link(message: Message) -> bool:
    if message is None:
        return False

    # Проверка сущностей (скрытые ссылки, упоминания)
    entities = list(message.entities or []) + list(message.caption_entities or [])
    for entity in entities:
        if entity.type in ("url", "text_link", "mention"):
            return True

    # Берем текст или подпись к фото, чтобы не было ошибки NoneType
    text = message.text or message.caption or ""
    
    # Улучшенная регулярка (ловит http, www, t.me, @юзернеймы и домены)
    pattern = r"(https?://|www\.|t\.me/|telegram\.me/|@[a-zA-Z0-9_]{4,}|\b[a-zA-Z0-9][a-zA-Z0-9-]*\.(ru|com|net|org|io|me|tv|info|xyz|site|online|app|dev|su)\b)"
    
    if re.search(pattern, text, re.IGNORECASE):
        return True

    return False