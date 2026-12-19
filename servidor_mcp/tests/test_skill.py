"""Testes da skill consultar-observatorio, com o anti-deriva do catálogo.

A skill é gerada de catalogo.py (servidor_mcp/skill.py). Estes testes são a
trava: se o SKILL.md citar código ou apelido fora do catálogo, ou se uma
série do catálogo ficar fora do mapa da skill, a suíte falha.
"""

from __future__ import annotations

import hashlib
import re
import unittest

from servidor_mcp import catalogo, skill


def _linhas_do_mapa() -> list[tuple[int, str, list[str]]]:
    linhas = []
    for linha in skill.TEXTO.splitlines():
        m = re.match(r"\| (\d+) \| (.+?) \| (.+?) \|$", linha)
        if m:
            linhas.append((int(m.group(1)), m.group(2), [a.strip() for a in m.group(3).split(",")]))
    return linhas


class TestSkill(unittest.TestCase):
    def test_frontmatter_bate_com_o_manifesto(self):
        self.assertTrue(skill.TEXTO.startswith("---\n"))
        bloco = skill.TEXTO.split("---\n", 2)[1]
        self.assertIn(f"name: {skill.FRONTMATTER['name']}", bloco)
        self.assertIn(f"description: {skill.FRONTMATTER['description']}", bloco)
        e = skill.entrada()
        self.assertEqual(e["frontmatter"], skill.FRONTMATTER)
        self.assertEqual(e["resources"][0]["digest"],
                         "sha256:" + hashlib.sha256(skill.TEXTO.encode("utf-8")).hexdigest())
        self.assertEqual(e["resources"][0]["size"], len(skill.TEXTO.encode("utf-8")))
        # O nome da skill é a última pasta da URI, como a extensão exige.
        self.assertEqual(skill.URI, f"skill://{skill.NOME}/SKILL.md")

    def test_mapa_cobre_exatamente_o_catalogo(self):
        linhas = _linhas_do_mapa()
        self.assertEqual({cod for cod, _, _ in linhas}, set(catalogo.SERIES),
                         "o mapa da skill precisa listar todas as séries do catálogo, nem mais nem menos")
        for cod, nome, apelidos in linhas:
            meta = catalogo.SERIES[cod]
            self.assertEqual(nome, meta["nome"], cod)
            self.assertEqual(apelidos, meta["apelidos"], cod)

    def test_nenhum_apelido_ou_codigo_fora_do_catalogo(self):
        for cod, _nome, apelidos in _linhas_do_mapa():
            for apelido in apelidos:
                self.assertEqual(catalogo.resolver(apelido), cod, apelido)
        # Códigos citados nas convenções do texto corrido existem no catálogo.
        for cod in (432, 1178, 4390, 1, 10813, 5793, 5727):
            self.assertIn(cod, catalogo.SERIES)

    def test_suspensas_citadas_sao_as_do_catalogo(self):
        for cod, m in catalogo.SERIES.items():
            if m["produtor"] is not catalogo.BCB:
                self.assertIn(f"({cod})", skill.TEXTO, f"série suspensa {cod} fora da skill")
        self.assertIn("OBS_MCP_LIBERAR_RESTRITAS", skill.TEXTO)
        self.assertIn("indicador_suspenso", skill.TEXTO)

    def test_topicos_obrigatorios(self):
        for trecho in ("get_latest_indicator", "get_indicator_history", "calculate_adjustment",
                       "compare_indicators", "500 pontos", "url_observatorio", "data_ultima_coleta",
                       "codigo_sgs", "data_referencia", "indicador_desconhecido",
                       "posteriores ao", "PTAX", "432", "1178"):
            self.assertIn(trecho, skill.TEXTO, trecho)
        self.assertLess(len(skill.TEXTO.encode("utf-8")), 32 * 1024, "skill curta, bem abaixo do limite de 1 MB")


if __name__ == "__main__":
    unittest.main()
