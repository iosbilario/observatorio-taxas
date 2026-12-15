"""Reserva OData da coleta: principal falha, OData responde.

Em 14/12/2026 a interface principal do SGS (api.bcb.gov.br) passou a
manhã devolvendo 503 e a coleta ficou sem dado novo. A nova plataforma
do SGS, lançada em 15/12/2026, expõe a interface OData; ela entra como
reserva dentro de fetch_pontos, sem virar a fonte principal.

Defeitos do OData medidos no lançamento e cobertos aqui: teto de 500
itens por página com paginação manual por $skip, e HTTP 200 com lista
vazia para código inválido ou período vazio, que é falha, não série
vazia válida. A 432 continua vindo com datas futuras também no OData,
e o descarte de futuro da coleta continua valendo nesse caminho.

    python -m unittest tests.test_fetch_odata_reserva -v
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import fetch  # noqa: E402

BASE = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"


def params_de(url):
    """Query da chamada OData como dict simples. O espaço vai como %20,
    nunca como +, porque a plataforma responde 400 para o +."""
    assert "+" not in urlparse(url).query
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


class Resposta:
    """requests.Response simulada, com o corpo como texto para o
    parse_float=str do código valer igual ao de verdade."""

    def __init__(self, corpo, status=200):
        self._texto = corpo if isinstance(corpo, str) else json.dumps(corpo)
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} erro simulado")

    def json(self, **kwargs):
        return json.loads(self._texto, **kwargs)


def odata(pontos):
    """Corpo OData a partir de [(data_iso, valor_texto), ...]. O valor vai
    como número no JSON, com a formatação dada, igual à plataforma."""
    itens = ",".join(
        f'{{"CodigoSerie":432,"Data":"{d}","DataFim":null,"Valor":{v}}}'
        for d, v in pontos)
    return f'{{"@odata.context":"$metadata#Valores","value":[{itens}]}}'


class ReservaOData(unittest.TestCase):

    def test_principal_falha_e_odata_responde(self):
        chamadas = []

        def get(url, timeout=None, params=None):
            chamadas.append((url, params))
            if "api.bcb.gov.br" in url:
                return Resposta("indisponível", status=503)
            # OData devolve do mais novo para o mais antigo no ultimos.
            return Resposta(odata([("2026-12-11", "5.10"),
                                   ("2026-12-10", "5.25"),
                                   ("2026-12-09", "1621.00")]))

        erro = io.StringIO()
        with mock.patch.object(fetch.requests, "get", get), \
                contextlib.redirect_stderr(erro):
            pontos = fetch.fetch_pontos(BASE, 432, ultimos=3)
        self.assertEqual(pontos, [{"data": "09/12/2026", "valor": "1621.00"},
                                  {"data": "10/12/2026", "valor": "5.25"},
                                  {"data": "11/12/2026", "valor": "5.10"}])
        self.assertIn("OData respondeu", erro.getvalue())
        params = params_de(chamadas[1][0])
        self.assertEqual(params["$filter"], "CodigoSerie eq 432")
        self.assertEqual(params["$orderby"], "Data desc")
        self.assertEqual(params["$top"], "3")

    def test_principal_saudavel_nao_chama_odata(self):
        chamadas = []

        def get(url, timeout=None, params=None):
            chamadas.append(url)
            return Resposta([{"data": "11/12/2026", "valor": "0.36"}])

        with mock.patch.object(fetch.requests, "get", get):
            pontos = fetch.fetch_pontos(BASE, 433, ultimos=8)
        self.assertEqual(pontos, [{"data": "11/12/2026", "valor": "0.36"}])
        self.assertEqual(len(chamadas), 1)
        self.assertIn("api.bcb.gov.br", chamadas[0])

    def test_odata_vazio_e_falha_nao_serie_vazia(self):
        def get(url, timeout=None, params=None):
            if "api.bcb.gov.br" in url:
                return Resposta("indisponível", status=503)
            return Resposta('{"@odata.context":"$metadata#Valores","value":[]}')

        with mock.patch.object(fetch.requests, "get", get):
            with self.assertRaises(RuntimeError) as ctx:
                fetch.fetch_pontos(BASE, 999999, ultimos=8)
        self.assertIn("interface principal", str(ctx.exception))
        self.assertIn("resposta OData vazia", str(ctx.exception))

    def test_paginacao_acima_de_500_no_intervalo(self):
        inicio = date(2023, 1, 1)
        total = 1003
        todos = [(inicio + timedelta(days=i)).isoformat() for i in range(total)]
        skips = []

        def get(url, timeout=None, params=None):
            if "api.bcb.gov.br" in url:
                return Resposta("indisponível", status=502)
            params = params_de(url)
            skips.append(int(params["$skip"]))
            self.assertEqual(params["$top"], "500")
            self.assertIn("Data ge 2023-01-01", params["$filter"])
            self.assertIn("Data le 2025-09-29", params["$filter"])
            pagina = todos[int(params["$skip"]):int(params["$skip"]) + 500]
            return Resposta(odata([(d, "1.00") for d in pagina]))

        with mock.patch.object(fetch.requests, "get", get), \
                contextlib.redirect_stderr(io.StringIO()):
            pontos = fetch.fetch_pontos(BASE, 1, data_inicial="01/01/2023",
                                        data_final="29/09/2025")
        self.assertEqual(skips, [0, 500, 1000])
        self.assertEqual(len(pontos), total)
        self.assertEqual(pontos[0]["data"], "01/01/2023")
        self.assertEqual(len({p["data"] for p in pontos}), total)

    def test_data_futura_do_odata_continua_descartada_na_coleta(self):
        """432 pela reserva: ultimos só traz futuro, a janela completa até
        hoje também vem do OData e o histórico gravado para em hoje."""
        hoje = date(2026, 12, 15)
        fim = date(2027, 1, 27)   # vigência até a próxima reunião do Copom

        def get(url, timeout=None, params=None):
            if "api.bcb.gov.br" in url:
                return Resposta("indisponível", status=503)
            params = params_de(url)
            if params["$orderby"] == "Data desc":
                dias = [fim - timedelta(days=i) for i in range(int(params["$top"]))]
            else:
                ini = hoje - timedelta(days=fetch.JANELA_FUTURA_DIAS)
                dias = [ini + timedelta(days=i)
                        for i in range((hoje - ini).days + 1)]
            return Resposta(odata([(d.isoformat(), "13.75") for d in dias]))

        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            (r / "data").mkdir(); (r / "docs" / "data").mkdir(parents=True)
            cfg = {"base_url": BASE,
                   "series": [{"codigo": 432, "nome": "Meta Selic (% a.a.)"}]}

            class Relogio(datetime):
                @classmethod
                def now(cls, tz=None):
                    return datetime(2026, 12, 15, 12, 0, tzinfo=tz)

            with mock.patch.multiple(fetch, DATA_DIR=r / "data",
                                     DOCS_DATA_DIR=r / "docs" / "data",
                                     CHANGELOG_PATH=r / "CHANGELOG.md",
                                     load_config=lambda: cfg, datetime=Relogio), \
                    mock.patch.object(fetch.requests, "get", get), \
                    mock.patch("builtins.print"), \
                    contextlib.redirect_stderr(io.StringIO()):
                fetch.main()
            h = json.loads((r / "data" / "432_history.json").read_text())
        datas = [datetime.strptime(p["data"], "%d/%m/%Y").date() for p in h]
        self.assertEqual(datas[-1], hoje)
        self.assertFalse([d for d in datas if d > hoje])


if __name__ == "__main__":
    unittest.main()
