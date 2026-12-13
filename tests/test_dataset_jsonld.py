"""JSON-LD de Dataset válido para o Google em todo o site gerado.

O Search Console apontou itens de Dataset sem name e sem description
(inválidos para pesquisas aprimoradas), sem license e creator, e um
provider com tipo que o Google não aceita. Este teste varre o docs/
commitado e garante os campos em todo Dataset publicado.

    python -m unittest tests.test_dataset_jsonld -v
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SCRIPT = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def datasets():
    for pagina in sorted(DOCS.rglob("*.html")):
        texto = pagina.read_text(encoding="utf-8", errors="ignore")
        for bloco in SCRIPT.findall(texto):
            yield from _andar(json.loads(bloco), pagina.relative_to(DOCS))


def _andar(no, pagina):
    if isinstance(no, dict):
        if no.get("@type") == "Dataset":
            yield pagina, no
        for valor in no.values():
            yield from _andar(valor, pagina)
    elif isinstance(no, list):
        for valor in no:
            yield from _andar(valor, pagina)


class TestDatasetJsonLd(unittest.TestCase):
    def test_todo_dataset_tem_campos_obrigatorios_e_recomendados(self):
        encontrados = list(datasets())
        self.assertGreater(len(encontrados), 40)
        for pagina, ds in encontrados:
            with self.subTest(pagina=str(pagina), nome=ds.get("name")):
                for campo in ("name", "description", "license", "creator"):
                    self.assertTrue(ds.get(campo), f"{pagina}: Dataset sem {campo}")
                criador = ds["creator"]
                if isinstance(criador, dict) and "@id" not in criador:
                    self.assertIn(criador.get("@type"), ("Organization", "Person"))
                    self.assertTrue(criador.get("name"))
                provedor = ds.get("provider")
                if isinstance(provedor, dict):
                    # O Google só aceita Organization ou Person em provider.
                    self.assertIn(provedor.get("@type"), ("Organization", "Person"))


if __name__ == "__main__":
    unittest.main()
