#!/usr/bin/env python3
"""
fetch_juros.py — Coletor semanal das taxas de juros de crédito por instituição.

Fonte: conjunto "Taxas de juros de operações de crédito por instituição
financeira" do Portal de Dados Abertos do Banco Central, servido pelo serviço
Olinda taxaJuros v2 (OData). Licença do conjunto: ODbL, confirmada no campo
de licença da página do conjunto (license_id "odc-odbl", 27/12/2026).

Para cada uma das 29 combinações de segmento e modalidade de
scripts/juros_modalidades.py, guarda a janela mais recente publicada:

  - modalidades "diaria": a janela de cinco dias úteis mais nova de
    ConsultaUnificada (InicioPeriodo/FimPeriodo);
  - modalidades "mensal" (financiamento imobiliário): o mês mais novo de
    TaxasJurosMensalPorMes (anoMes).

O resultado é um retrato só, data/taxas_juros.json, que substitui o anterior
a cada coleta. Quem gera as páginas é scripts/build_juros.py, sem rede,
a partir desse retrato (o mesmo desenho da coleta do IPCA por região: coletar
e gerar são passos separados, e a regeneração do CI não depende da fonte).

A fonte tem defasagem habitual de 14 dias úteis, então a coleta é semanal
(.github/workflows/taxas-juros.yml), em passo separado da coleta horária do
SGS. Falha em qualquer modalidade aborta a coleta SEM tocar no retrato
anterior: página com meia tabela é pior que página com a janela passada.

    python scripts/fetch_juros.py
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from urllib.parse import quote, urlencode

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import juros_modalidades as jm  # noqa: E402

BASE = "https://olinda.bcb.gov.br/olinda/servico/taxaJuros/versao/v2/odata"
DATASET_URL = "https://dadosabertos.bcb.gov.br/dataset/taxas-de-juros-de-operacoes-de-credito"
SAIDA = ROOT / "data" / "taxas_juros.json"
TIMEOUT = 120          # o Olinda é lento; medido em segundos por requisição
TENTATIVAS = 3
BRT = timezone(timedelta(hours=-3))
CABECALHOS = {"User-Agent": "ObservatorioDeTaxas/1.0 (+https://observatoriodetaxas.tec.br)"}


def buscar(entidade: str, params: dict) -> list[dict]:
    """GET OData com tentativas; devolve a lista `value` ou levanta.

    A query é montada à mão com espaços em %20: o serviço rejeita o `+` que
    requests e urlencode põem por padrão (o $orderby vira valor não
    permitido e a resposta é 400).
    """
    consulta = urlencode({"$format": "json", **params}, quote_via=quote)
    url = f"{BASE}/{entidade}?{consulta}"
    ultimo_erro: Exception | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, headers=CABECALHOS, timeout=TIMEOUT)
            r.raise_for_status()
            return r.json()["value"]
        except (requests.RequestException, ValueError, KeyError) as erro:
            ultimo_erro = erro
            print(f"[aviso] {entidade} tentativa {tentativa}/{TENTATIVAS}: {erro}")
            if tentativa < TENTATIVAS:
                time.sleep(5 * tentativa)
    raise RuntimeError(f"{entidade}: falhou após {TENTATIVAS} tentativas: {ultimo_erro}")


def conferir_parametros(linhas: list[dict]) -> dict[tuple[str, str], dict]:
    """Confere a tabela local contra o ParametrosConsulta da fonte.

    Devolve {(codigo_segmento, codigo_modalidade): linha da fonte}. Se a
    fonte ganhar ou perder uma combinação, ou mudar o tipo de uma delas, a
    coleta para aqui: a divergência vira decisão editorial registrada, não
    página nova silenciosa nem página sumida.
    """
    fonte = {(l["codigoSegmento"], l["codigoModalidade"]): l for l in linhas}
    local = set(jm.POR_CHAVE)
    if set(fonte) != local:
        faltam = sorted(local - set(fonte))
        sobram = sorted(set(fonte) - local)
        raise SystemExit(
            "ParametrosConsulta diverge de scripts/juros_modalidades.py: "
            f"na tabela local e fora da fonte: {faltam}; na fonte e fora da tabela local: {sobram}. "
            "Atualize a tabela e os slugs antes de coletar.")
    for chave, m in jm.POR_CHAVE.items():
        tipo_fonte = fonte[chave]["tipoModalidade"]
        esperado = "D" if m["tipo"] == "diaria" else "M"
        if tipo_fonte != esperado:
            raise SystemExit(
                f"tipoModalidade de {chave} mudou na fonte: {tipo_fonte}, esperado {esperado}.")
    return fonte


def _instituicoes(linhas: list[dict]) -> list[dict]:
    """Normaliza e ordena as linhas de instituição de uma janela.

    Ordem: taxa ao mês crescente, com a posição da fonte como desempate. A
    tabela é fiel à fonte: nenhuma instituição é omitida e taxa de 0,00%
    fica como a fonte publica.
    """
    saida = [{
        "nome": l["InstituicaoFinanceira"],
        "cnpj8": l["cnpj8"],
        "posicao": int(l["Posicao"]),
        "taxa_mes": float(l["TaxaJurosAoMes"]),
        "taxa_ano": float(l["TaxaJurosAoAno"]),
    } for l in linhas]
    saida.sort(key=lambda i: (i["taxa_mes"], i["posicao"]))
    return saida


def coletar_diaria(m: dict) -> dict:
    """A janela de cinco dias úteis mais recente de uma modalidade diária."""
    linhas = buscar("ConsultaUnificada", {
        "$filter": (f"codigoSegmento eq '{m['codigo_segmento']}' "
                    f"and codigoModalidade eq '{m['codigo_modalidade']}'"),
        "$orderby": "InicioPeriodo desc",
        "$top": 1000,
    })
    if not linhas:
        raise RuntimeError(f"sem linhas para {m['slug']}")
    inicio = max(l["InicioPeriodo"] for l in linhas)
    janela = [l for l in linhas if l["InicioPeriodo"] == inicio]
    return {"inicio": inicio, "fim": janela[0]["FimPeriodo"],
            "instituicoes": _instituicoes(janela)}


def coletar_mensal(m: dict, nome_fonte: str) -> dict:
    """O mês mais recente de uma modalidade mensal (imobiliário)."""
    linhas = buscar("TaxasJurosMensalPorMes", {
        "$filter": f"Modalidade eq '{nome_fonte}'",
        "$orderby": "anoMes desc",
        "$top": 1000,
    })
    if not linhas:
        raise RuntimeError(f"sem linhas para {m['slug']}")
    ano_mes = max(l["anoMes"] for l in linhas)
    janela = [l for l in linhas if l["anoMes"] == ano_mes]
    return {"ano_mes": ano_mes, "mes": janela[0]["Mes"],
            "instituicoes": _instituicoes(janela)}


def coletar() -> dict:
    fonte = conferir_parametros(buscar("ParametrosConsulta", {"$top": 200}))
    modalidades = []
    for m in jm.MODALIDADES:
        nome_fonte = fonte[(m["codigo_segmento"], m["codigo_modalidade"])]["modalidade"]
        if m["tipo"] == "diaria":
            janela = coletar_diaria(m)
        else:
            janela = coletar_mensal(m, nome_fonte)
        if not janela["instituicoes"]:
            raise RuntimeError(f"modalidade {m['slug']} sem instituições na janela")
        modalidades.append({
            "slug": m["slug"],
            "segmento": m["segmento"],
            "codigo_segmento": m["codigo_segmento"],
            "codigo_modalidade": m["codigo_modalidade"],
            "modalidade": nome_fonte,
            "tipo": m["tipo"],
            **janela,
        })
        rotulo = (f"{janela['inicio']} a {janela['fim']}" if m["tipo"] == "diaria"
                  else janela["ano_mes"])
        print(f"{m['slug']}: {len(janela['instituicoes'])} instituições, janela {rotulo}")
    return {
        "fonte": {
            "nome": "Taxas de juros de operações de crédito por instituição financeira",
            "publicador": "Banco Central do Brasil",
            "conjunto": DATASET_URL,
            "servico": f"{BASE}/",
            "licenca": "ODbL 1.0",
            "licenca_url": "https://opendatacommons.org/licenses/odbl/1-0/",
        },
        "coletado_em": datetime.now(BRT).strftime("%Y-%m-%d"),
        "modalidades": modalidades,
    }


def main() -> int:
    retrato = coletar()
    texto = json.dumps(retrato, ensure_ascii=False, indent=1) + "\n"
    tmp = SAIDA.with_suffix(".json.tmp")
    tmp.write_text(texto, encoding="utf-8")
    tmp.replace(SAIDA)
    total = sum(len(m["instituicoes"]) for m in retrato["modalidades"])
    print(f"Retrato gravado em {SAIDA.relative_to(ROOT)}: "
          f"{len(retrato['modalidades'])} modalidades, {total} linhas de instituição.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
