from __future__ import annotations

import unittest
from urllib.parse import parse_qs, urlparse

from antt_monitor.models.item import ResenhaSource
from antt_monitor.services.antt_service import ANTTService
from antt_monitor.settings.config import ANTTConfig


def make_config() -> ANTTConfig:
    return ANTTConfig(
        base_url="https://anttlegis.antt.gov.br/",
        tematicas_url="https://anttlegis.antt.gov.br/action/ActionDatalegis.php",
        vinculos_url="https://anttlegis.antt.gov.br/action/TematicaAction.php",
        cod_modulo="421",
        cod_menu="8719",
        tematica_label="",
        cotematica="15971753",
        parent_tematica="",
        use_system_proxy=False,
        resenha_sources=[ResenhaSource(label="Teste", params={})],
    )


class ANTTServiceTest(unittest.TestCase):
    def test_normalizar_link_texto_uses_fallback_menu_and_module(self) -> None:
        service = ANTTService(make_config())

        link = service.normalizar_link(
            "javascript:LinkTexto('RES','123','1','2026','SUROC')",
            fallback_cod_modulo="999",
            fallback_cod_menu="7782",
        )

        query = parse_qs(urlparse(link).query)
        self.assertEqual(query["acao"], ["detalharAtosArvore"])
        self.assertEqual(query["tipo"], ["RES"])
        self.assertEqual(query["numeroAto"], ["123"])
        self.assertEqual(query["seqAto"], ["1"])
        self.assertEqual(query["valorAno"], ["2026"])
        self.assertEqual(query["orgao"], ["SUROC"])
        self.assertEqual(query["cod_modulo"], ["999"])
        self.assertEqual(query["cod_menu"], ["7782"])


if __name__ == "__main__":
    unittest.main()
