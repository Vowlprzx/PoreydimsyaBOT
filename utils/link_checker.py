# -*- coding: utf-8 -*-
import re


_LINK_PATTERNS = (
    r"https?://",
    r"www\.",
    r"t\.me/",
    r"telegram\.me/",
    r"@[a-zA-Z0-9_]{4,}",
    r"\b[a-zA-Z0-9][a-zA-Z0-9-]*\.(ru|com|net|org|io|me|tv|info|xyz|site|online|app|dev|su)\b",
)
_LINK_REGEX = re.compile("|".join(_LINK_PATTERNS), re.IGNORECASE)


def contains_link(message_or_text) -> bool:
    """Принимает Message или str. Возвращает True, если есть ссылка/упоминание/домен."""
    if message_or_text is None:
        return False

    if isinstance(message_or_text, str):
        text = message_or_text
        entities = []
        caption_entities = []
    else:
        entities = list(getattr(message_or_text, "entities", None) or [])
        caption_entities = list(getattr(message_or_text, "caption_entities", None) or [])
        text = (getattr(message_or_text, "text", None) or getattr(message_or_text, "caption", None) or "")

    for entity in entities + caption_entities:
        if getattr(entity, "type", None) in ("url", "text_link", "mention"):
            return True

    if not text:
        return False

    if _LINK_REGEX.search(text):
        return True

    return False