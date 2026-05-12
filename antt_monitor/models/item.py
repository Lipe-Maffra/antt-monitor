from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(slots=True)
class AtoItem:
    titulo: str
    link: str
    data: date
    link_titulo: str
    act_identity: str
    fonte: str = ""


@dataclass(slots=True, frozen=True)
class ResenhaSource:
    label: str
    params: dict[str, str]
