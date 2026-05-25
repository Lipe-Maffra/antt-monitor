from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any
from urllib.parse import parse_qs, urlencode, urljoin, urlparse

import requests
from bs4 import BeautifulSoup, NavigableString

from antt_monitor.models.item import AtoItem
from antt_monitor.settings.config import ANTTConfig
from antt_monitor.utils.text import clean_text, normalize_text, parse_data_br_any


class ANTTService:
    def __init__(self, config: ANTTConfig, session: requests.Session | None = None) -> None:
        self.config = config
        self.session = session or requests.Session()
        self.session.trust_env = config.use_system_proxy

    def filter_by_keywords(
        self,
        items: list[AtoItem],
        keywords: list[str],
        raw_keywords: list[str],
    ) -> list[AtoItem]:
        if not keywords:
            return items

        filtered = [item for item in items if any(keyword in normalize_text(item.titulo) for keyword in keywords)]
        if filtered:
            logging.info("Filtro por KEYWORDS %s (itens %d -> %d).", raw_keywords, len(items), len(filtered))
        else:
            logging.info("Nenhum vinculo com KEYWORDS %s.", raw_keywords)
        return filtered

    def choose_most_recent(
        self,
        items: list[AtoItem],
        keywords: list[str],
        raw_keywords: list[str],
    ) -> AtoItem | None:
        if not items:
            return None

        candidates = items
        if keywords:
            with_keywords = [item for item in items if any(keyword in normalize_text(item.titulo) for keyword in keywords)]
            if with_keywords:
                logging.info(
                    "Prioridade por KEYWORDS %s (itens %d -> %d).",
                    raw_keywords,
                    len(items),
                    len(with_keywords),
                )
                candidates = with_keywords

        def number_in_title(title: str) -> int:
            match = re.search(r"\b(\d{1,6})\b", title)
            return int(match.group(1)) if match else -1

        return sorted(
            candidates,
            key=lambda item: (item.data, number_in_title(item.titulo), item.titulo),
            reverse=True,
        )[0]

    def deduplicate_by_act(self, items: list[AtoItem]) -> list[AtoItem]:
        if not items:
            return items

        grouped: dict[str, AtoItem] = {}
        duplicates = 0
        for item in items:
            key = item.act_identity or item.link or item.titulo
            current = grouped.get(key)
            if not current:
                grouped[key] = item
                continue

            duplicates += 1
            if self._score_item(item) > self._score_item(current):
                grouped[key] = item

        if duplicates:
            logging.info("Duplicados por ato consolidados: %d item(ns) descartado(s).", duplicates)
        return list(grouped.values())

    def resolver_cotematica_por_label(self, label_hint: str) -> str | None:
        target = normalize_text(label_hint)
        candidates: list[tuple[str, str]] = []

        soup = self._fetch_tematicas(
            {"acao": "recuperarTematicasCollapse", "cod_modulo": self.config.cod_modulo, "cod_menu": self.config.cod_menu}
        )
        candidates.extend(self._collect_candidates(soup, target))

        if not candidates and label_hint:
            soup = self._fetch_tematicas(
                {
                    "acao": "recuperarTematicasCollapse",
                    "cod_modulo": self.config.cod_modulo,
                    "cod_menu": self.config.cod_menu,
                    "letra": label_hint,
                }
            )
            candidates.extend(self._collect_candidates(soup, target))

        if not candidates and label_hint and self.config.parent_tematica:
            soup = self._fetch_tematicas(
                {
                    "acao": "recuperarTematicasCollapse",
                    "cod_modulo": self.config.cod_modulo,
                    "cod_menu": self.config.cod_menu,
                    "letra": label_hint,
                    "co_tematica": self.config.parent_tematica,
                }
            )
            candidates.extend(self._collect_candidates(soup, target))

        if not candidates:
            logging.warning("Nao encontrei tematica com label ~= '%s'.", label_hint)
            return None

        def score(text: str) -> tuple[int, int]:
            number_count = len(re.findall(r"\d+", text))
            bonus = 1 if ("TABELA" in normalize_text(text) or "COEFICIENT" in normalize_text(text)) else 0
            return bonus, number_count

        chosen = max(candidates, key=lambda item: score(item[0]))[1]
        logging.info("Tematica resolvida por LABEL: '%s' -> cotematica=%s", label_hint, chosen)
        return chosen

    def listar_vinculos(self, cotematica: str) -> list[AtoItem]:
        params = {
            "acao": "abrirVinculos",
            "cotematica": cotematica,
            "cod_menu": self.config.cod_menu,
            "cod_modulo": self.config.cod_modulo,
        }
        response = self.session.get(self.config.vinculos_url, params=params, timeout=30)
        response.raise_for_status()
        response.encoding = "ISO-8859-1"
        soup = BeautifulSoup(response.text, "lxml")

        items = self._list_links_by_blocks(soup)
        if not items:
            logging.warning("Nenhum bloco de ato identificado; usando extracao legada por links.")
            items = self._list_links_legacy(soup)

        logging.info("Vinculos capturados: %d", len(items))
        return items

    def listar_resenhas_extras(self) -> list[AtoItem]:
        items: list[AtoItem] = []
        for source in self.config.resenha_sources:
            response = self.session.get(self.config.tematicas_url, params=source.params, timeout=30)
            response.raise_for_status()
            response.encoding = "ISO-8859-1"
            soup = BeautifulSoup(response.text, "lxml")

            captured = 0
            for article in soup.select("article.ato"):
                anchor = article.select_one("div.ementa a[href], div.ementa a[onclick], a[href], a[onclick]")
                if not anchor:
                    continue

                raw_link = (anchor.get("href") or anchor.get("onclick") or "").strip()
                raw_text = clean_text(anchor.get_text(" ", strip=True))
                if not raw_link or not raw_text:
                    continue

                context = clean_text(article.get_text(" ", strip=True))
                title = self._clean_review_title(raw_text)
                link = self.normalizar_link(
                    raw_link,
                    fallback_cod_modulo=source.params.get("cod_modulo", ""),
                    fallback_cod_menu=source.params.get("cod_menu", ""),
                )
                items.append(
                    AtoItem(
                        titulo=title,
                        link=link,
                        data=parse_data_br_any(context) or parse_data_br_any(title) or date.today(),
                        link_titulo=title,
                        act_identity=self.extrair_identidade_ato(raw_link),
                        fonte=source.label,
                    )
                )
                captured += 1

            logging.info("Itens capturados em %s: %d", source.label, captured)
        return items

    def normalizar_link(
        self,
        raw_link: str,
        fallback_cod_modulo: str = "",
        fallback_cod_menu: str = "",
    ) -> str:
        if not raw_link:
            return ""

        stripped = raw_link.strip()
        parsed = self._parse_link_texto(stripped)
        if parsed:
            cod_modulo = fallback_cod_modulo or self.config.cod_modulo
            cod_menu = fallback_cod_menu or self.config.cod_menu
            return self._build_detalhar_atos_url(parsed, cod_modulo, cod_menu)

        full_link = urljoin(self.config.base_url, stripped)
        parsed_url = urlparse(full_link)
        query = parse_qs(parsed_url.query, keep_blank_values=True)
        action = (query.get("acao") or [""])[0]

        if action == "abrirTextoAto":
            act_fields = self._extract_act_fields_from_query(query)
            if act_fields:
                cod_modulo = fallback_cod_modulo or (query.get("cod_modulo") or [self.config.cod_modulo])[0] or self.config.cod_modulo
                cod_menu = fallback_cod_menu or (query.get("cod_menu") or [self.config.cod_menu])[0] or self.config.cod_menu
                return self._build_detalhar_atos_url(act_fields, cod_modulo, cod_menu)

            if fallback_cod_modulo:
                query["cod_modulo"] = [fallback_cod_modulo]
            if fallback_cod_menu:
                query["cod_menu"] = [fallback_cod_menu]

            flat_query = {key: value[0] if len(value) == 1 else value for key, value in query.items()}
            normalized_query = urlencode(flat_query, doseq=True, safe="/")
            return parsed_url._replace(query=normalized_query).geturl()

        return full_link

    def extrair_identidade_ato(self, raw_link: str) -> str:
        parsed = self._parse_link_texto(raw_link)
        if parsed:
            return "|".join([parsed["tipo"], parsed["numero"], parsed["seq"], parsed["ano"], parsed["orgao"]])

        full_link = urljoin(self.config.base_url, (raw_link or "").strip())
        query = parse_qs(urlparse(full_link).query)
        act_fields = self._extract_act_fields_from_query(query)
        if act_fields:
            return "|".join(
                [act_fields["tipo"], act_fields["numero"], act_fields["seq"], act_fields["ano"], act_fields["orgao"]]
            )
        return full_link

    def _fetch_tematicas(self, params: dict[str, str]) -> BeautifulSoup:
        response = self.session.get(self.config.tematicas_url, params=params, timeout=30)
        response.raise_for_status()
        response.encoding = "ISO-8859-1"
        return BeautifulSoup(response.text, "lxml")

    def _collect_candidates(self, soup: BeautifulSoup, target: str) -> list[tuple[str, str]]:
        candidates: list[tuple[str, str]] = []
        for anchor in soup.select("a[href], a[onclick]"):
            text = clean_text(anchor.get_text(" ", strip=True))
            if target and target not in normalize_text(text):
                continue

            cotematica = None
            onclick = anchor.get("onclick") or ""
            onclick_match = re.search(r"abrirVinculos\('(\d+)'\s*,", onclick)
            if onclick_match:
                cotematica = onclick_match.group(1)
            else:
                href = anchor.get("href") or ""
                href_match = re.search(r"cotematica=(\d+)", href)
                if href_match:
                    cotematica = href_match.group(1)

            if cotematica:
                candidates.append((text, cotematica))
        return candidates

    def _parse_link_texto(self, raw_link: str) -> dict[str, str] | None:
        if not raw_link:
            return None

        match = re.search(
            r'LinkTexto\(\s*[\'"](?P<tipo>[^\'"]+)[\'"]\s*,\s*[\'"](?P<numero>\d+)[\'"]\s*,\s*[\'"](?P<seq>[^\'"]+)[\'"]\s*,\s*[\'"](?P<ano>\d{4})[\'"]\s*,\s*[\'"](?P<orgao>[^\'"]*)[\'"]',
            raw_link.strip(),
        )
        if not match:
            return None
        return {key: (match.group(key) or "").strip() for key in ("tipo", "numero", "seq", "ano", "orgao")}

    def _extract_act_fields_from_query(self, query: dict[str, list[str]]) -> dict[str, str] | None:
        tipo = (query.get("tipo") or query.get("sgl_tipo") or [""])[0].strip()
        numero = (query.get("numeroAto") or query.get("num_ato") or [""])[0].strip()
        seq = (query.get("seqAto") or query.get("seq_ato") or [""])[0].strip()
        ano = (query.get("valorAno") or query.get("vlr_ano") or [""])[0].strip()
        orgao = (query.get("orgao") or query.get("sgl_orgao") or [""])[0].strip()
        if not (tipo and numero and seq and ano):
            return None
        return {"tipo": tipo, "numero": numero, "seq": seq, "ano": ano, "orgao": orgao}

    def _build_detalhar_atos_url(self, act_fields: dict[str, str], cod_modulo: str, cod_menu: str) -> str:
        query = {
            "acao": "detalharAtosArvore",
            "tipo": act_fields["tipo"],
            "numeroAto": act_fields["numero"],
            "seqAto": act_fields["seq"],
            "valorAno": act_fields["ano"],
            "orgao": act_fields["orgao"],
            "cod_modulo": cod_modulo,
            "cod_menu": cod_menu,
        }
        return f"{self.config.base_url}action/ActionDatalegis.php?{urlencode(query, doseq=True, safe='/')}"

    def _title_from_act_block(self, block: Any) -> str:
        paragraph = block.find("p")
        if paragraph:
            parts: list[str] = []
            for child in paragraph.contents:
                if getattr(child, "name", None) == "em":
                    break
                if isinstance(child, NavigableString):
                    parts.append(str(child))
                else:
                    parts.append(child.get_text(" ", strip=True))

            title = clean_text(" ".join(parts))
            if title:
                return re.sub(r"\s+", " ", title).strip()

        text = clean_text(block.get_text(" ", strip=True))
        text = text.split("(Redacao dada pela", 1)[0]
        text = text.split("Redacoes Anteriores", 1)[0]
        return re.sub(r"\s+", " ", text).strip()

    def _list_links_by_blocks(self, soup: BeautifulSoup) -> list[AtoItem]:
        items: list[AtoItem] = []
        for block in soup.select("div.ato"):
            link_anchor = None
            raw_link = ""
            for anchor in block.select("a[href], a[onclick]"):
                href = (anchor.get("href") or "").strip()
                onclick = (anchor.get("onclick") or "").strip()
                candidate_link = href if "LinkTexto(" in href else onclick
                if "LinkTexto(" not in candidate_link:
                    continue
                link_anchor = anchor
                raw_link = candidate_link
                break

            if not link_anchor or not raw_link:
                continue

            title = self._title_from_act_block(block)
            link_title = clean_text(link_anchor.get_text(" ", strip=True))
            context = clean_text(block.get_text(" ", strip=True))
            items.append(
                AtoItem(
                    titulo=title or link_title,
                    link=self.normalizar_link(raw_link),
                    data=parse_data_br_any(link_title) or parse_data_br_any(context) or date.today(),
                    link_titulo=link_title,
                    act_identity=self.extrair_identidade_ato(raw_link),
                )
            )
        return items

    def _list_links_legacy(self, soup: BeautifulSoup) -> list[AtoItem]:
        items: list[AtoItem] = []
        for anchor in soup.select("a[href], a[onclick]"):
            title = clean_text(anchor.get_text(" ", strip=True))
            href = (anchor.get("href") or "").strip()
            onclick = (anchor.get("onclick") or "").strip()
            raw_link = href or onclick
            if not title or not raw_link:
                continue

            is_act = (
                "LinkTexto(" in raw_link
                or "acao=abrirTextoAto" in raw_link
                or "acao=detalharAtosArvore" in raw_link
            )
            if not is_act:
                continue

            parent = anchor.find_parent()
            context = title
            if parent:
                context = f"{title} {clean_text(parent.get_text(' ', strip=True))}"

            items.append(
                AtoItem(
                    titulo=title,
                    link=self.normalizar_link(raw_link),
                    data=parse_data_br_any(context) or date.today(),
                    link_titulo=title,
                    act_identity=self.extrair_identidade_ato(raw_link),
                )
            )
        return items

    def _clean_review_title(self, text: str) -> str:
        without_suffix = re.sub(r"\s+\d{2}/\d{2}/\d{4}\s*\|\s*\d{2}:\d{2}:\d{2}\s*$", "", text)
        return re.sub(r"\s+", " ", without_suffix).strip()

    def _is_main_act_title(self, title: str) -> bool:
        normalized = normalize_text(title)
        return any(
            normalized.startswith(prefix)
            for prefix in ("PORTARIA ", "RESOLUCAO ", "DELIBERACAO ", "DECISAO ", "INSTRUCAO ", "ATO ")
        )

    def _score_item(self, item: AtoItem) -> tuple[int, int, int, str]:
        return (
            1 if self._is_main_act_title(item.titulo) else 0,
            1 if "acao=detalharAtosArvore" in item.link else 0,
            len(item.titulo),
            item.titulo,
        )
