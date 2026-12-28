"""A agenda da semana (/calendario/semana/).

A semana é segunda a domingo e sai da data dos dados, como o resto do
calendário. As expectativas deste teste derivam da própria página e do
catálogo de eventos (data/calendario.json): a janela é a que o título da
página exibe, os sete dias são os dessa janela e os eventos esperados são
os do catálogo que caem dentro dela. Nada de nome de evento fixo: a
versão anterior deste teste esperava o IPCA-15 de dezembro de 2026 e
quebrou na virada de semana de 28/12/2026, quando o evento saiu da
janela (falha pré-existente no main, conferida numa base limpa).

    python -m unittest tests.test_calendario_semana -v
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_calendario as cal  # noqa: E402


def _data(txt: str) -> date:
    return datetime.strptime(txt, "%d/%m/%Y").date()


class TestSemanaDe(unittest.TestCase):
    def test_limites(self):
        # 27/12/2026 é domingo: a semana dele começa na segunda 21/12.
        self.assertEqual(cal.semana_de(date(2026, 12, 27)), (date(2026, 12, 21), date(2026, 12, 27)))
        # Numa segunda, a semana começa nela mesma.
        self.assertEqual(cal.semana_de(date(2026, 12, 21)), (date(2026, 12, 21), date(2026, 12, 27)))
        # No meio da semana, idem.
        self.assertEqual(cal.semana_de(date(2026, 12, 24)), (date(2026, 12, 21), date(2026, 12, 27)))


class TestPaginaSemana(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs" / "calendario" / "semana" / "index.html").read_text(encoding="utf-8")
        cls.eventos = json.loads((ROOT / "data" / "calendario.json").read_text(encoding="utf-8"))["eventos"]
        m = re.search(r"A semana econômica: (\d{2}/\d{2}/\d{4}) a (\d{2}/\d{2}/\d{4})", cls.html)
        if m is None:
            raise AssertionError("título da página sem a janela da semana")
        cls.ini, cls.fim = _data(m.group(1)), _data(m.group(2))
        cls.semana_html, _, cls.depois_html = cls.html.partition("<h2>Depois desta semana</h2>")

    def _na_janela(self, ev: dict) -> bool:
        return self.ini.isoformat() <= ev["data_prevista"] <= self.fim.isoformat()

    def test_janela_do_titulo_e_a_semana_civil_dos_dados(self):
        self.assertEqual(self.ini.weekday(), 0)          # começa numa segunda
        self.assertEqual(self.fim - self.ini, timedelta(days=6))
        self.assertEqual(cal.semana_de(self.ini), (self.ini, self.fim))
        m = re.search(r"Semana calculada com os dados de (\d{2}/\d{2}/\d{4})", self.html)
        self.assertIsNotNone(m)
        self.assertEqual(cal.semana_de(_data(m.group(1))), (self.ini, self.fim))

    def test_sete_dias_e_eventos_da_semana(self):
        for i in range(7):
            dia = self.ini + timedelta(days=i)
            self.assertIn(f"{cal.DIAS_SEMANA[i]}, {dia.strftime('%d/%m/%Y')}", self.semana_html)
        esperados = [ev for ev in self.eventos if self._na_janela(ev)]
        for ev in esperados:
            self.assertIn(ev["titulo"], self.semana_html)
            self.assertIn(f'href="../{ev["id"]}/"', self.semana_html)
        # Nenhum evento a mais nem a menos nos blocos dos sete dias.
        links = re.findall(r'<li><a href="\.\./[^"/]+/"', self.semana_html)
        self.assertEqual(len(links), len(esperados))
        if not esperados:
            self.assertIn("Nenhuma divulgação prevista.", self.semana_html)
        # Eventos fora da janela não vazam para os blocos da semana.
        fora = [ev for ev in self.eventos if not self._na_janela(ev)]
        for ev in fora:
            self.assertNotIn(f'href="../{ev["id"]}/"', self.semana_html)

    def test_depois_da_semana_lista_os_proximos_do_catalogo(self):
        self.assertTrue(self.depois_html, "página sem a seção Depois desta semana")
        proximos = [ev for ev in self.eventos if ev["data_prevista"] > self.fim.isoformat()][:5]
        self.assertTrue(proximos, "catálogo sem evento depois da janela da página")
        for ev in proximos:
            self.assertIn(ev["titulo"], self.depois_html)
            self.assertIn(f'href="../{ev["id"]}/"', self.depois_html)


if __name__ == "__main__":
    unittest.main()
