from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

from antt_monitor.models.item import AtoItem


class StateService:
    def __init__(self, state_file: Path, max_seen_keys: int) -> None:
        self.state_file = state_file
        self.max_seen_keys = max_seen_keys

    def load(self) -> dict[str, Any]:
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                logging.warning("Estado invalido em %s; iniciando estado vazio: %s", self.state_file, exc)
                self._backup_invalid_state()
                return {}
        return {}

    def save(self, state: dict[str, Any]) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temp_file = self.state_file.with_suffix(f"{self.state_file.suffix}.tmp")
        temp_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_file.replace(self.state_file)

    def _backup_invalid_state(self) -> None:
        backup_file = self.state_file.with_suffix(f"{self.state_file.suffix}.invalid")
        try:
            self.state_file.replace(backup_file)
            logging.warning("Estado invalido preservado em %s", backup_file)
        except OSError as exc:
            logging.warning("Nao foi possivel preservar estado invalido: %s", exc)

    def merge_seen_keys(self, seen_keys: list[str], new_keys: list[str]) -> list[str]:
        seen_set = set(seen_keys)
        for key in new_keys:
            if key not in seen_set:
                seen_keys.append(key)
                seen_set.add(key)

        if self.max_seen_keys and len(seen_keys) > self.max_seen_keys:
            return seen_keys[-self.max_seen_keys :]
        return seen_keys

    def item_keys(self, item: AtoItem) -> list[str]:
        primary_ref = item.act_identity or item.link
        candidates = [self.item_key_hash(item.titulo, primary_ref)]

        alt_titles = [item.titulo, item.link_titulo]
        alt_refs = [item.act_identity, item.link]
        seen = set(candidates)
        for title in alt_titles:
            if not title:
                continue
            for ref in alt_refs:
                if not ref:
                    continue
                key = self.item_key_hash(title, ref)
                if key not in seen:
                    candidates.append(key)
                    seen.add(key)
        return candidates

    @staticmethod
    def item_key_hash(title: str, reference: str) -> str:
        return hashlib.sha1(f"{title}|{reference}".encode("utf-8")).hexdigest()
