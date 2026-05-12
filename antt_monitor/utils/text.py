from __future__ import annotations

import html
import re
import unicodedata
from datetime import date, datetime


def clean_env(value: str | None) -> str:
    if not value:
        return ""
    return value.strip()


def normalize_text(value: str) -> str:
    if not value:
        return ""
    normalized = unicodedata.normalize("NFD", value).encode("ascii", "ignore").decode("ascii")
    return normalized.upper().strip()


def clean_text(value: str) -> str:
    if not value:
        return ""
    return re.sub(r"[\x00-\x08\x0B-\x1F\x7F]", "", html.unescape(value)).strip()


def parse_data_br_any(value: str) -> date | None:
    meses_pt = {
        "JANEIRO": 1,
        "FEVEREIRO": 2,
        "MARCO": 3,
        "ABRIL": 4,
        "MAIO": 5,
        "JUNHO": 6,
        "JULHO": 7,
        "AGOSTO": 8,
        "SETEMBRO": 9,
        "OUTUBRO": 10,
        "NOVEMBRO": 11,
        "DEZEMBRO": 12,
    }

    direct_match = re.search(r"\b(\d{2})/(\d{2})/(\d{4})\b", value)
    if direct_match:
        try:
            return datetime.strptime(direct_match.group(0), "%d/%m/%Y").date()
        except ValueError:
            return None

    normalized = normalize_text(value)
    long_match = re.search(r"\b(\d{1,2})\s+DE\s+([A-Z]+)\s+DE\s+(\d{4})\b", normalized)
    if not long_match:
        return None

    month = meses_pt.get(long_match.group(2))
    if not month:
        return None

    try:
        return date(int(long_match.group(3)), month, int(long_match.group(1)))
    except ValueError:
        return None


def split_emails(value: str) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in re.split(r"[;,]+", value) if item.strip()]


def safe_slug(value: str, max_length: int = 60) -> str:
    sanitized = re.sub(r"[^A-Za-z0-9_-]+", "_", value)
    return sanitized[:max_length] or "antt"
