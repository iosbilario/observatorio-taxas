"""Tabela de instituições no padrão da família Table do Refy Design (PR 3).

A especificação veio do MCP do Refy (refy_component da família Table,
@refy-design/web 1.43.0): busca para listas longas (searchable), cabeçalhos
ordenáveis com ciclo crescente, decrescente e ordem original (Enter ou
Espaço no cabeçalho), números com align="num" e estado vazio no lugar das
linhas. A busca "tabela de dados ordenável" trouxe a Table em primeiro
(14,91); a DataGrid, alternativa mais pesada, ficou descartada no estudo.

O padrão vale só para a tabela completa de instituições das páginas de
modalidade de /taxas-de-juros/ (818 linhas no conjunto). A tabela nasce
completa e legível no HTML gerado; docs/tabela.js é melhoria progressiva
(cria os botões de ordenação, revela os controles e filtra as linhas), e o
comportamento é exercitado de verdade pela bancada de Node,
tests/tabela_harness.js. O índice da seção, com as tabelas por público,
fica fora deste PR.

    python -m unittest tests.test_refy_table -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_juros as bj  # noqa: E402

DOCS = ROOT / "docs"
SECAO = DOCS / "taxas-de-juros"
RETRATO = json.loads((ROOT / "data" / "taxas_juros.json").read_text(encoding="utf-8"))


class TestEstruturaGerada(unittest.TestCase):
    def test_modalidades_tem_o_padrao_e_o_indice_nao(self):
        for m in RETRATO["modalidades"]:
            html = (SECAO / m["slug"] / "index.html").read_text(encoding="utf-8")
            self.assertIn('<table class="tabela-refy" data-tabela>', html, m["slug"])
            self.assertIn('data-tabela-controles hidden', html, m["slug"])
            self.assertIn(f'for="busca-{m["slug"]}"', html, m["slug"])
            self.assertIn(f'id="busca-{m["slug"]}" data-tabela-busca', html, m["slug"])
            self.assertIn('data-tabela-status role="status"', html, m["slug"])
            self.assertIn('<th scope="col" data-ordem="numero">Posição</th>', html, m["slug"])
            self.assertIn('<th scope="col" data-ordem="texto">Instituição</th>', html, m["slug"])
            self.assertIn('data-ordem="numero" aria-sort="ascending">Taxa ao mês</th>',
                          html, m["slug"])
            self.assertIn('data-tabela-vazia hidden', html, m["slug"])
            self.assertIn('<script src="/tabela.js?v=1" defer></script>', html, m["slug"])
            self.assertIn(".tabela-ordena", html, m["slug"])
            # Atribuição e licença dos dados seguem visíveis.
            self.assertIn("licença ODbL", html, m["slug"])
            self.assertIn("sem omitir instituição", html, m["slug"])
        indice = (SECAO / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("data-tabela", indice)

    def test_unidade_do_gerador(self):
        m = {
            "modalidade": "Cheque especial - Prefixado",
            "slug": "cheque-especial-pessoa-fisica",
            "segmento": "Pessoa Física",
            "codigo_segmento": "1",
            "codigo_modalidade": "216101",
            "tipo": "diaria",
            "inicio": "2026-12-01", "fim": "2026-12-05",
            "instituicoes": [
                {"nome": "Banco B", "taxa_mes": 2.0, "taxa_ano": 26.8},
                {"nome": "Banco A", "taxa_mes": 1.0, "taxa_ano": 12.7},
            ],
        }
        m["instituicoes"].sort(key=lambda i: i["taxa_mes"])
        html = bj.pagina_modalidade(m, "8 de dezembro de 2026")
        self.assertIn('data-tabela', html)
        self.assertIn('aria-sort="ascending"', html)
        self.assertIn("/tabela.js?v=1", html)


class TestBancadaNode(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_comportamento_da_tabela(self):
        bancada = ROOT / "tests" / "tabela_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "tabela.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for nome in (
            "controles nascem escondidos e o script os revela",
            "cabeçalhos ganham botões de ordenação",
            "ordenar por instituição: crescente, decrescente e ordem original",
            "ordenar por taxa ao ano usa o valor numérico, não o texto",
            "aria-sort acompanha a coluna e a direção ativas",
            "buscar filtra por nome sem acento e anuncia a contagem",
            "busca sem resultado mostra o estado vazio",
            "limpar a busca restaura todas as linhas",
        ):
            self.assertIn(f"ok - {nome}", r.stdout)


if __name__ == "__main__":
    unittest.main()
