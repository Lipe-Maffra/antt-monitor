from __future__ import annotations

import logging

import requests

from antt_monitor.models.item import AtoItem
from antt_monitor.services.antt_service import ANTTService
from antt_monitor.services.email_service import EmailService
from antt_monitor.services.pdf_service import PDFService
from antt_monitor.services.state_service import StateService
from antt_monitor.settings.config import AppConfig


class MonitorService:
    def __init__(
        self,
        config: AppConfig,
        antt_service: ANTTService,
        state_service: StateService,
        pdf_service: PDFService,
        email_service: EmailService,
    ) -> None:
        self.config = config
        self.antt_service = antt_service
        self.state_service = state_service
        self.pdf_service = pdf_service
        self.email_service = email_service

    def run(self) -> int:
        cotematica = self.config.antt.cotematica
        tematica_txt = self.config.antt.tematica_label or (
            f"cotematica={self.config.antt.cotematica}" if self.config.antt.cotematica else ""
        )

        if not cotematica:
            if not self.config.antt.tematica_label:
                logging.error("Defina ANTT_TEMATICA_LABEL ou ANTT_COTEMATICA no .env")
                return 1
            cotematica = self.antt_service.resolver_cotematica_por_label(self.config.antt.tematica_label)
            if not cotematica:
                logging.error(
                    "Nao foi possivel resolver a tematica pelo label '%s'",
                    self.config.antt.tematica_label,
                )
                return 1

        if not tematica_txt:
            tematica_txt = f"cotematica={cotematica}"

        try:
            items = self.antt_service.listar_vinculos(cotematica)
            items.extend(self.antt_service.listar_resenhas_extras())
        except requests.exceptions.ProxyError:
            logging.error(
                "Falha ao acessar o site da ANTT por problema de proxy. "
                "Verifique a conexao de rede e as configuracoes de proxy do ambiente."
            )
            return 1
        except requests.exceptions.RequestException as exc:
            logging.error("Falha ao acessar o site da ANTT: %s", exc)
            return 1

        items = self.antt_service.deduplicate_by_act(items)
        if not items:
            logging.warning("Nenhum vinculo encontrado para cotematica=%s.", cotematica)
            return 0

        if self.config.show_sample > 0:
            if self.config.log_item_details:
                logging.info("Amostra de titulos (top %d):", self.config.show_sample)
                for item in sorted(items, key=lambda current: (current.data, current.titulo), reverse=True)[: self.config.show_sample]:
                    logging.info(" - %s | %s", item.data.strftime("%d/%m/%Y"), item.titulo)
            else:
                logging.info("Amostra de titulos suprimida por seguranca. Defina LOG_ITEM_DETAILS=1 para habilitar.")

        filtered_items = self.antt_service.filter_by_keywords(items, self.config.keywords, self.config.raw_keywords)
        if not filtered_items:
            return 0

        state = self.state_service.load()
        seen_list = state.get("seen_keys")
        if not isinstance(seen_list, list):
            seen_list = []
        seen_keys = set(seen_list)

        last_key = state.get("last_key")
        if last_key and last_key not in seen_keys:
            seen_list.append(last_key)
            seen_keys.add(last_key)

        pending: list[tuple[AtoItem, str, list[str]]] = []
        pending_keys: set[str] = set()
        for item in filtered_items:
            item_keys = self.state_service.item_keys(item)
            if any(key in seen_keys or key in pending_keys for key in item_keys):
                continue
            pending.append((item, item_keys[0], item_keys))
            pending_keys.update(item_keys)

        if not pending:
            logging.info("Nada a fazer: nenhum vinculo novo.")
            return 0

        ignored_keys: list[str] = []
        original_pending = list(pending)
        if len(pending) > 1:
            most_recent = self.antt_service.choose_most_recent(
                [item for item, _, _ in pending],
                self.config.keywords,
                self.config.raw_keywords,
            )
            if most_recent:
                pending = [current for current in pending if current[0] == most_recent]
                for item, _, item_keys in original_pending:
                    if item != most_recent:
                        ignored_keys = self.state_service.merge_seen_keys(ignored_keys, item_keys)
                logging.info("Enviando apenas o vinculo mais recente identificado.")

        sent_keys: list[str] = []
        last_sent_key = ""
        failures = 0

        for item, item_key, item_keys in pending:
            try:
                pdf_file = self.pdf_service.generate(item, tematica_txt, cotematica, item_key)
                self.email_service.send_pdf(pdf_file, item, tematica_txt)
                self.pdf_service.cleanup(pdf_file)
                sent_keys = self.state_service.merge_seen_keys(sent_keys, item_keys)
                last_sent_key = item_key
            except Exception as exc:
                failures += 1
                logging.error("Erro ao gerar/enviar item %s: %s", item_key[:8], exc)

        if sent_keys:
            merged_sent = self.state_service.merge_seen_keys(sent_keys, ignored_keys)
            state["seen_keys"] = self.state_service.merge_seen_keys(seen_list, merged_sent)
            state["last_key"] = last_sent_key
            self.state_service.save(state)

        if failures:
            logging.error("Processo finalizado com %d falha(s).", failures)
            return 1
        return 0
