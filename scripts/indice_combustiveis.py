#!/usr/bin/env python3
"""
indice_combustiveis.py — Índice de Combustíveis por Estado (ICE-UF).

Calcula, a partir do retrato data/combustiveis.json (médias mensais
oficiais do Levantamento de Preços de Combustíveis da ANP), quanto os
combustíveis pesam em cada estado em relação ao Brasil, com o Brasil
valendo 100, no recorte gasolina comum e botijão de gás (GLP P13):

    ICE-UF = 0,45 × A + 0,35 × B + 0,20 × D

    A = preço médio mensal da gasolina comum na UF / o do Brasil × 100
    B = preço médio mensal do botijão na UF / o do Brasil × 100
    D = média, dos dois produtos, de (1 + variação de 12 meses da UF) /
        (1 + variação de 12 meses do Brasil) × 100

A metodologia é a versão 1 do desenho aprovado pelo Leandro em
30/12/2026 (~/workspace/observatorio-indices-uf/desenho-indices-uf.md):
pesos fixos e publicados, base Brasil = 100 sem renormalizar por
mínimo e máximo, média mensal (a semana é ruidosa nas UFs de amostra
curta) e a dispersão interna de preços fora da nota, porque nas UFs
pequenas a amostra semanal é curta demais para pontuar.

O resultado é data/indices-uf.json: a metodologia com a versão dela,
as edições mensais com a nota e os três componentes de cada UF (nota
sem decomposição não é publicada) e o registro de mudanças. A página
do índice e o bloco nas fichas dos estados leem este arquivo; esta
etapa não gera página nenhuma.

Regra de estabilidade, do desenho: a edição publicada de um mês nunca
é reescrita. Quando a ANP revisa preços de um mês já publicado, a
edição fica como saiu, a revisão é anotada uma única vez no registro
de mudanças e entra no cálculo das edições seguintes (a variação de
12 meses delas usa os preços como o retrato os traz). Sem retrato
novo, a regeneração reproduz o arquivo byte a byte.

Roda dentro de build_combustiveis.main() e sozinho:

    python scripts/indice_combustiveis.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import combustiveis_catalogo as cc  # noqa: E402

DATA = ROOT / "data"
RETRATO = DATA / "combustiveis.json"
SAIDA = DATA / "indices-uf.json"

VERSAO_METODOLOGIA = 1
PESO_A = 0.45
PESO_B = 0.35
PESO_D = 0.20
# (chave do produto no retrato, prefixo dos insumos, chave do componente)
PRODUTOS = (("gasolina-comum", "gasolina", "a_gasolina"),
            ("glp", "glp", "b_glp"))
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

METODOLOGIA = {
    "versao": VERSAO_METODOLOGIA,
    "formula": "ICE-UF = 0,45 × A + 0,35 × B + 0,20 × D",
    "base": "Brasil = 100",
    "granularidade": "mensal",
    "recorte": ["gasolina-comum", "glp"],
    "componentes": {
        "a_gasolina": {
            "peso": PESO_A,
            "descricao": "Preço médio mensal da gasolina comum na UF dividido "
                         "pelo preço médio mensal do Brasil, vezes 100."},
        "b_glp": {
            "peso": PESO_B,
            "descricao": "Preço médio mensal do botijão de gás (GLP P13) na UF "
                         "dividido pelo preço médio mensal do Brasil, vezes 100."},
        "d_variacao_12m": {
            "peso": PESO_D,
            "descricao": "Média, dos dois produtos, de (1 + variação de 12 meses "
                         "da UF) dividido por (1 + variação de 12 meses do "
                         "Brasil), vezes 100."},
    },
    "fora_da_nota": "A dispersão interna de preços da UF (coeficiente de "
                    "variação dos preços semanais dentro do estado) não entra "
                    "na nota: nas UFs de amostra semanal curta ela é ruidosa "
                    "demais para pontuar. Ela aparece como informação na ficha "
                    "do estado, com o número de postos pesquisados.",
    "regra_de_revisao": "A edição publicada de um mês nunca é reescrita. Se a "
                        "ANP revisar preços mensais de um mês já publicado, a "
                        "edição fica como saiu, a revisão é anotada no registro "
                        "de mudanças deste arquivo e entra no cálculo das "
                        "edições seguintes.",
}


def _mes_menos_12(mes: str) -> str:
    ano, m = (int(p) for p in mes.split("-"))
    return f"{ano - 1:04d}-{m:02d}"


def _mes_extenso(mes: str) -> str:
    ano, m = (int(p) for p in mes.split("-"))
    return f"{MESES[m - 1]} de {ano}"


def _serie_mensal(retrato: dict, uf: str | None, produto: str) -> dict[str, float]:
    """{mês: preço médio} do produto no Brasil (uf=None) ou na UF."""
    if uf is None:
        serie = retrato["mensal"]["brasil"].get(produto, [])
    else:
        serie = retrato["mensal"]["estados"].get(uf, {}).get(produto, [])
    return {p["mes"]: p["medio"] for p in serie}


def _insumos(retrato: dict, uf: str | None, mes: str) -> dict | None:
    """Os oito preços de que uma nota precisa (UF e Brasil, no mês e 12
    meses antes, dos dois produtos). None se faltar qualquer um."""
    anterior = _mes_menos_12(mes)
    insumos: dict[str, float] = {}
    for produto, prefixo, _ in PRODUTOS:
        da_uf = _serie_mensal(retrato, uf, produto)
        do_brasil = _serie_mensal(retrato, None, produto)
        for rotulo, serie, valor_mes in (
                ("uf", da_uf, mes), ("uf_12m", da_uf, anterior),
                ("brasil", do_brasil, mes), ("brasil_12m", do_brasil, anterior)):
            if valor_mes not in serie:
                return None
            insumos[f"{prefixo}_{rotulo}"] = serie[valor_mes]
    return insumos


def _nota(insumos: dict) -> tuple[float, dict[str, float]]:
    """(nota, componentes sem arredondar) a partir dos insumos."""
    a = insumos["gasolina_uf"] / insumos["gasolina_brasil"] * 100
    b = insumos["glp_uf"] / insumos["glp_brasil"] * 100
    d = sum(
        (insumos[f"{prefixo}_uf"] / insumos[f"{prefixo}_uf_12m"])
        / (insumos[f"{prefixo}_brasil"] / insumos[f"{prefixo}_brasil_12m"]) * 100
        for _, prefixo, _ in PRODUTOS) / len(PRODUTOS)
    return PESO_A * a + PESO_B * b + PESO_D * d, {
        "a_gasolina": a, "b_glp": b, "d_variacao_12m": d}


def _resultado(uf: str, nome: str, insumos: dict) -> dict:
    nota, componentes = _nota(insumos)
    return {
        "uf": uf,
        "nome": nome,
        "nota": round(nota, 1),
        "componentes": {chave: round(valor, 1)
                        for chave, valor in componentes.items()},
        "insumos": insumos,
    }


def calcular_edicao(retrato: dict, mes: str) -> dict:
    """A edição de um mês, calculada do retrato como ele está. UF sem
    qualquer um dos preços necessários fica fora da nota e entra em
    sem_dados: nota sem decomposição não é publicada."""
    resultados = []
    insumos_brasil = _insumos(retrato, None, mes)
    if insumos_brasil is not None:
        resultados.append({
            "uf": "BR", "nome": "Brasil", "nota": 100.0,
            "componentes": {"a_gasolina": 100.0, "b_glp": 100.0,
                            "d_variacao_12m": 100.0},
            "insumos": insumos_brasil})
    sem_dados: list[str] = []
    for est in cc.ESTADOS:
        insumos = _insumos(retrato, est["uf"], mes)
        if insumos is None:
            sem_dados.append(est["uf"])
            continue
        resultados.append(_resultado(est["uf"], est["nome"], insumos))
    return {
        "mes": mes,
        "metodologia_versao": VERSAO_METODOLOGIA,
        "coletado_em": retrato["coletado_em"],
        "resultados": resultados,
        "sem_dados": sem_dados,
    }


def meses_de_edicao(retrato: dict) -> list[str]:
    """Os meses que rendem edição: o Brasil tem os dois produtos no mês
    e 12 meses antes, e ao menos uma UF tem a conta completa no mês."""
    meses = []
    for mes in sorted(_serie_mensal(retrato, None, "gasolina-comum")):
        if _insumos(retrato, None, mes) is None:
            continue
        if any(_insumos(retrato, est["uf"], mes) is not None
               for est in cc.ESTADOS):
            meses.append(mes)
    return meses


def _registrar_revisao(retrato: dict, publicada: dict, registro: list[dict]) -> None:
    """Se o retrato atual já não reproduz os insumos da edição
    publicada (a ANP revisou o mês), anota uma vez no registro. A
    edição em si não é tocada."""
    mes = publicada["mes"]
    if any(r.get("mes") == mes and r.get("tipo") == "revisao_da_fonte"
           for r in registro):
        return
    fresca = calcular_edicao(retrato, mes)
    atuais = {r["uf"]: r for r in fresca["resultados"]}
    revisou = {r["uf"] for r in publicada["resultados"]} != set(atuais)
    if not revisou:
        revisou = any(r["insumos"] != atuais[r["uf"]]["insumos"]
                      for r in publicada["resultados"])
    if revisou:
        registro.append({
            "mes": mes,
            "tipo": "revisao_da_fonte",
            "detectada_na_coleta_de": retrato["coletado_em"],
            "nota": f"A ANP revisou preços mensais de {_mes_extenso(mes)} que "
                    "entram nesta edição. Pela regra da metodologia, a edição "
                    "publicada está mantida como saiu; a revisão entra no "
                    "cálculo das edições seguintes.",
        })


def gerar(retrato: dict, existente: dict | None = None) -> dict:
    """O documento completo do índice. Edição já publicada (mesmo mês,
    no arquivo existente) é preservada como saiu; mês novo é calculado
    do retrato atual."""
    publicadas: dict[str, dict] = {}
    registro: list[dict] = []
    if existente:
        publicadas = {e["mes"]: e for e in existente.get("edicoes", [])}
        registro = [dict(r) for r in existente.get("registro_mudancas", [])]
    edicoes = []
    for mes in sorted(set(meses_de_edicao(retrato)) | set(publicadas)):
        if mes in publicadas:
            edicao = publicadas[mes]
            _registrar_revisao(retrato, edicao, registro)
            edicoes.append(edicao)
        else:
            edicoes.append(calcular_edicao(retrato, mes))
    return {
        "indice": "ICE-UF",
        "nome": "Índice de Combustíveis por Estado (ICE-UF)",
        "descricao": "Quanto os combustíveis pesam em cada estado em relação "
                     "ao Brasil (Brasil = 100), no recorte gasolina comum e "
                     "botijão de gás (GLP P13), calculado das médias mensais "
                     "oficiais do Levantamento de Preços de Combustíveis "
                     "da ANP.",
        "fonte": retrato["fonte"],
        "gerado_de": "data/combustiveis.json",
        "metodologia": METODOLOGIA,
        "edicoes": edicoes,
        "registro_mudancas": registro,
    }


def atualizar(retrato: dict | None = None, saida: Path = SAIDA) -> dict:
    """Regenera data/indices-uf.json a partir do retrato, preservando
    as edições já publicadas. Sem mudança, o arquivo não é reescrito."""
    if retrato is None:
        retrato = json.loads(RETRATO.read_text(encoding="utf-8"))
    existente = None
    if saida.exists():
        existente = json.loads(saida.read_text(encoding="utf-8"))
    documento = gerar(retrato, existente)
    texto = json.dumps(documento, ensure_ascii=False, indent=1) + "\n"
    if not saida.exists() or saida.read_text(encoding="utf-8") != texto:
        saida.write_text(texto, encoding="utf-8")
    return documento


def main(argv: list[str] | None = None) -> None:
    documento = atualizar()
    ultima = documento["edicoes"][-1]
    print(f"ICE-UF: {len(documento['edicoes'])} edições mensais "
          f"({documento['edicoes'][0]['mes']} a {ultima['mes']}) "
          f"em data/indices-uf.json.")


if __name__ == "__main__":
    main()
