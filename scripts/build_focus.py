#!/usr/bin/env python3
"""
build_focus.py — Página do Boletim Focus: /focus/.

Coleta as expectativas anuais do mercado na API Olinda do Banco Central
(serviço Expectativas, recurso ExpectativasMercadoAnuais, baseCalculo 0, que
é a resposta mais recente de cada instituição nos 30 dias anteriores à data da
estatística) e gera docs/focus/index.html com a mediana das projeções para o
ano corrente e os três seguintes, mais a comparação com quatro semanas antes.

A coleta grava data/focus.json (e o espelho docs/data/focus.json). Se a API
não responder, a página é gerada do último arquivo guardado, sem derrubar o
pipeline. As projeções são das instituições que respondem ao Banco Central,
que só calcula as estatísticas. Conteúdo informativo, sem recomendação.

    python scripts/build_focus.py
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402

BASE_URL = bi.BASE_URL
FOCUS_URL = f"{BASE_URL}/focus/"
API = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais"
ARQUIVO = ROOT / "data" / "focus.json"
OUT = ROOT / "docs" / "focus" / "index.html"

# indicador na API, rótulo na página, unidade, casas
INDICADORES = [
    ("IPCA", "IPCA (inflação no ano)", "%", 2),
    ("Selic", "Selic (meta no fim do ano)", "% a.a.", 2),
    ("PIB Total", "PIB (crescimento no ano)", "%", 2),
    ("Câmbio", "Dólar (fim do ano)", "R$ ", 2),
    ("IGP-M", "IGP-M (no ano)", "%", 2),
    ("Taxa de desocupação", "Taxa de desocupação (fim do ano)", "%", 1),
    ("Dívida líquida do setor público", "Dívida líquida do setor público (fim do ano)", "% do PIB", 1),
]


def consultar(desde: date) -> list[dict]:
    nomes = " or ".join(f"Indicador eq '{n}'" for n, *_ in INDICADORES)
    filtro = f"baseCalculo eq 0 and Data ge '{desde.isoformat()}' and ({nomes})"
    params = {"$filter": filtro,
              "$select": "Indicador,Data,DataReferencia,Mediana,Media,Minimo,Maximo,numeroRespondentes",
              "$orderby": "Data desc", "$top": "1000", "$format": "json"}
    # A Olinda não aceita "+" como espaço no filtro OData: precisa de %20.
    url = API + "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    req = urllib.request.Request(url, headers={"User-Agent": "observatorio-taxas"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["value"]


def coletar() -> dict:
    """Busca os últimos 45 dias e monta o retrato: última data de estatística
    e a data mais próxima de quatro semanas antes dela."""
    registros = consultar(date.today() - timedelta(days=45))
    if not registros:
        raise ValueError("API do Focus devolveu lista vazia")
    datas = sorted({r["Data"] for r in registros}, reverse=True)
    ultima = datas[0]
    alvo = (date.fromisoformat(ultima) - timedelta(weeks=4)).isoformat()
    anterior = min((d for d in datas if d < ultima), key=lambda d: abs((date.fromisoformat(d)
                   - date.fromisoformat(alvo)).days), default=None)
    def retrato(data: str | None) -> list[dict]:
        if not data:
            return []
        return sorted((r for r in registros if r["Data"] == data),
                      key=lambda r: (r["Indicador"], r["DataReferencia"]))
    return {"fonte": "Banco Central do Brasil, API Olinda, serviço Expectativas "
                      "(ExpectativasMercadoAnuais, baseCalculo 0)",
            "data_estatistica": ultima, "data_anterior": anterior,
            "registros": retrato(ultima), "registros_anteriores": retrato(anterior)}


def atualizar() -> None:
    """Coleta e grava o retrato em data/ (passo do monitor.yml, --coletar). Em
    falha de rede, mantém o último guardado."""
    try:
        texto = json.dumps(coletar(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    except Exception as exc:  # noqa: BLE001 — rede fora ou fonte instável
        print(f"[aviso] Focus: coleta falhou ({exc}); {ARQUIVO.name} mantido.")
        return
    if not ARQUIVO.exists() or ARQUIVO.read_text(encoding="utf-8") != texto:
        ARQUIVO.write_text(texto, encoding="utf-8")


def carregar() -> dict:
    """Retrato guardado. A geração da página não acessa a rede."""
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


def fmt_valor(unidade: str, casas: int, v: float) -> str:
    if unidade == "R$ ":
        return f"R$ {fmt_num(v, casas)}"
    return f"{fmt_num(v, casas)}{unidade}"


def data_br(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def pagina(dados: dict) -> str:
    ultima = dados["data_estatistica"]
    ano0 = date.fromisoformat(ultima).year
    anos = [str(ano0 + i) for i in range(4)]
    por_indicador: dict[str, dict[str, dict]] = {}
    for r in dados["registros"]:
        por_indicador.setdefault(r["Indicador"], {})[r["DataReferencia"]] = r
    anteriores: dict[tuple[str, str], dict] = {
        (r["Indicador"], r["DataReferencia"]): r for r in dados.get("registros_anteriores", [])}

    linhas, destaques = [], []
    for nome, rotulo, unidade, casas in INDICADORES:
        refs = por_indicador.get(nome, {})
        if not refs:
            continue
        celulas = []
        for ano in anos:
            r = refs.get(ano)
            celulas.append(f'<td class="num">{fmt_valor(unidade, casas, r["Mediana"])}</td>' if r
                           else '<td class="num">—</td>')
        atual = refs.get(str(ano0))
        delta = ""
        ant = anteriores.get((nome, str(ano0)))
        if atual and ant:
            d = atual["Mediana"] - ant["Mediana"]
            if abs(d) >= 0.005:
                sinal = "+" if d > 0 else "−"
                delta = f"{sinal}{fmt_num(abs(d), 2)} em 4 semanas"
            else:
                delta = "sem mudança em 4 semanas"
        resp = atual["numeroRespondentes"] if atual else "—"
        linhas.append(f"<tr><td>{bi.e(rotulo)}</td>{''.join(celulas)}"
                      f"<td>{bi.e(delta)}</td><td class=\"num\">{resp}</td></tr>")
        if nome in ("IPCA", "Selic", "PIB Total", "Câmbio") and atual:
            curto = {"IPCA": "IPCA", "Selic": "Selic", "PIB Total": "PIB", "Câmbio": "dólar"}[nome]
            destaques.append(f"{curto} de {fmt_valor(unidade, casas, atual['Mediana'])} em {ano0}")

    title = f"Boletim Focus hoje: projeções para {ano0} | Observatório de Taxas"
    desc = (f"Mediana das projeções do Boletim Focus de {data_br(ultima)}: " + ", ".join(destaques)
            + f", e os anos seguintes até {anos[-1]}. Expectativas das instituições que respondem ao "
              "Banco Central, coletadas na API Olinda.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Boletim Focus", FOCUS_URL)])
    jsonld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    cab_anos = "".join(f'<th scope="col">{a}</th>' for a in anos)
    corpo = f"""<article>
<h1>Boletim Focus: o que o mercado projeta</h1>
<p class="lead">Na estatística de {data_br(ultima)}, a mediana das projeções das instituições que respondem ao
Banco Central é: {bi.e(", ".join(destaques))}.</p>
<p class="mut">O Focus é o levantamento semanal de expectativas do Banco Central. As projeções são das
instituições participantes; o Banco Central só calcula as estatísticas das respostas. A mediana é o valor do
meio: metade das instituições projeta acima dela, metade abaixo. Projeção não é promessa nem recomendação.</p>
<div class="rolagem"><table class="tabela-hub"><caption>Projeções medianas do Boletim Focus por indicador e ano</caption><thead><tr><th scope="col">Indicador</th>{cab_anos}
<th scope="col">{ano0} contra 4 semanas antes</th><th scope="col">Respostas</th></tr></thead>
<tbody>{"".join(linhas)}</tbody></table></div>
<section class="card" aria-labelledby="como-t"><h2 id="como-t">Como ler e de onde vem</h2>
<p>Cada número é a mediana das projeções para o ano de referência, na estatística de {data_br(ultima)}
{f"comparada com a de {data_br(dados['data_anterior'])}" if dados.get("data_anterior") else ""}.
A coleta usa a base de cálculo 0 da API, que considera a resposta mais recente de cada instituição nos
30 dias anteriores à data da estatística, que é a base do relatório semanal.</p>
<p>Fonte: Banco Central do Brasil, API pública Olinda, serviço Expectativas
(<a href="https://www.bcb.gov.br/publicacoes/focus">Relatório Focus</a>). Os dados desta página, em JSON,
estão em <a href="{BASE_URL}/data/focus.json">focus.json</a>, e cada coleta que muda algum número vira um
commit no <a href="https://github.com/iosbilario/observatorio-taxas">repositório público</a>, então dá para
conferir o que o mercado projetava em cada semana. Para os números já realizados, veja os
<a href="{bi.HUB_URL}">indicadores de hoje</a>.</p></section>
</article>"""
    return bi.head(title, desc, FOCUS_URL, jsonld, crumb_html) + corpo + bi.rodape(
        "Expectativas de mercado levantadas pelo Banco Central do Brasil (Boletim Focus)")


def main() -> None:
    dados = carregar()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(pagina(dados), encoding="utf-8")
    print(f"Página do Focus gerada (estatística de {dados['data_estatistica']}).")


if __name__ == "__main__":
    if "--coletar" in sys.argv:
        atualizar()
    else:
        main()
