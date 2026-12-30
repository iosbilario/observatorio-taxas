#!/usr/bin/env python3
"""
build_ipca_regiao_grupo.py — IPCA por região e por grupo de despesas.

Fonte: IBGE, tabela 7060 do SIDRA ("IPCA - Variação mensal, acumulada no
ano, acumulada em 12 meses e peso mensal, para o índice geral, grupos,
subgrupos, itens e subitens de produtos e serviços"), pela API de agregados
v3 do IBGE. Conferido na API em 12/12/2026:

  - variáveis: 63 (variação mensal), 69 (acumulada no ano), 2265 (acumulada
    em 12 meses) e 66 (peso mensal), todas em %;
  - classificação 315 (geral, grupo, subgrupo, item e subitem): índice geral
    7169 e os nove grupos de despesas de nível 1 (7170, 7445, 7486, 7558,
    7625, 7660, 7712, 7766 e 7786);
  - localidades: N1 (Brasil), N6 (municípios) e N7 (regiões metropolitanas),
    as 16 áreas de coleta do IPCA.

Dois modos, de propósito separados:

  python scripts/build_ipca_regiao_grupo.py --coletar
      Consulta a API e grava o retrato em data/ipca_regiao_grupo.json (e o
      espelho docs/data/ipca_regiao_grupo.json). Quem roda este modo é o fetch.py, nas tentativas horárias de coleta do
      monitor.yml. Se a API não responder, mantém o retrato guardado e avisa, sem
      derrubar a coleta. Se nada mudou, o arquivo não é tocado, então a
      data da coleta exibida nas páginas é a data em que o retrato atual
      foi coletado.

  python scripts/build_ipca_regiao_grupo.py
      Gera as páginas só do retrato guardado, sem rede. É este modo que o
      build_indicadores.py chama em toda regeneração, inclusive no CI de
      PR, que não pode depender da API do IBGE.

Páginas geradas, todas em docs/indicadores/ para entrarem no sitemap pelo
gerador (render_index.py varre docs/indicadores/*/index.html):

  - ipca-por-regiao/   ranking das áreas no mês e em 12 meses;
  - ipca-por-grupo/    os nove grupos no Brasil, com peso e contribuição;
  - ipca-<área>/       uma página por área de coleta (ipca-sao-paulo/ etc.).

A contribuição de um grupo é calculada aqui, com a conta à vista nas
páginas: variação mensal do grupo vezes o peso mensal, dividido por 100,
em pontos percentuais. A soma das contribuições dos nove grupos fecha com
a variação do índice geral, a menos de arredondamento dos valores que a
API publica.

Licença: série do IBGE, nos mesmos termos do IPCA e do desemprego que o
site já publica (fonte declarada, sem relicenciar; ver LICENSE-DADOS.md).
Não entra no servidor MCP.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402

BASE_URL = bi.BASE_URL
REGIAO_URL = f"{BASE_URL}/indicadores/ipca-por-regiao/"
GRUPO_URL = f"{BASE_URL}/indicadores/ipca-por-grupo/"
IPCA_URL = f"{BASE_URL}/indicadores/ipca/"
IPCA12_URL = f"{BASE_URL}/indicadores/ipca-12-meses/"
JSON_URL = f"{BASE_URL}/data/ipca_regiao_grupo.json"
SIDRA_URL = "https://sidra.ibge.gov.br/tabela/7060"
API = "https://servicodados.ibge.gov.br/api/v3/agregados/7060"
ARQUIVO = ROOT / "data" / "ipca_regiao_grupo.json"
ESPELHO = ROOT / "docs" / "data" / "ipca_regiao_grupo.json"
OUT_DIR = ROOT / "docs" / "indicadores"

MESES = bi.MESES
PERIODOS = 13  # mês da competência e os 12 anteriores, para o histórico da área

# variável na API, chave no retrato, nome como a API publica
VARIAVEIS = [
    ("63", "mensal", "IPCA - Variação mensal"),
    ("69", "acumulada_ano", "IPCA - Variação acumulada no ano"),
    ("2265", "acumulada_12_meses", "IPCA - Variação acumulada em 12 meses"),
    ("66", "peso", "IPCA - Peso mensal"),
]
CHAVE_POR_VARIAVEL = {v: chave for v, chave, _ in VARIAVEIS}
GERAL = "7169"
# categoria na classificação 315, nome do grupo (sem o prefixo numérico da API)
GRUPOS = [
    ("7170", "Alimentação e bebidas"),
    ("7445", "Habitação"),
    ("7486", "Artigos de residência"),
    ("7558", "Vestuário"),
    ("7625", "Transportes"),
    ("7660", "Saúde e cuidados pessoais"),
    ("7712", "Despesas pessoais"),
    ("7766", "Educação"),
    ("7786", "Comunicação"),
]
FONTE = ("IBGE, SIDRA tabela 7060, pela API de agregados v3 "
         "(variáveis 63, 69, 2265 e 66; classificação 315)")

# Preposição do nome da área nas frases ("IPCA no Rio de Janeiro").
PREPOSICAO = {"Rio de Janeiro": "no", "Grande Vitória": "na"}


# --------------------------------------------------------------------- coleta
def url_consulta() -> str:
    categorias = ",".join([GERAL, *(g for g, _ in GRUPOS)])
    variaveis = "|".join(v for v, _, _ in VARIAVEIS)
    params = {"localidades": "N1[all]|N6[all]|N7[all]",
              "classificacao": f"315[{categorias}]"}
    return (f"{API}/periodos/-{PERIODOS}/variaveis/{variaveis}?"
            + urllib.parse.urlencode(params))


def consultar() -> list[dict]:
    req = urllib.request.Request(url_consulta(), headers={"User-Agent": "observatorio-taxas"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def _numero(bruto: str) -> float | None:
    """Valor da API ('0.36') em float. Os marcadores de ausência do SIDRA
    ('..', '...', '-') viram None e ficam fora do retrato."""
    try:
        return float(bruto)
    except (TypeError, ValueError):
        return None


def _periodo(bruto: str) -> str:
    return f"{bruto[:4]}-{bruto[4:6]}"


def slug_area(cidade: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", cidade).encode("ascii", "ignore").decode()
    return "ipca-" + re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")


def normalizar(bruto: list[dict], coletado_em: str) -> dict:
    """Resposta da API no retrato guardado: Brasil e áreas, cada um com o
    índice geral e os nove grupos, série mensal por variável."""
    locais: dict[str, dict] = {}
    periodos: set[str] = set()
    for variavel in bruto:
        chave = CHAVE_POR_VARIAVEL.get(str(variavel["id"]))
        if chave is None:
            continue
        for resultado in variavel["resultados"]:
            categoria = resultado["classificacoes"][0]["categoria"]
            (cat_id, cat_nome), = categoria.items()
            for serie in resultado["series"]:
                loc = serie["localidade"]
                cidade, _, uf = loc["nome"].partition(" - ")
                local = locais.setdefault(str(loc["id"]), {
                    "id": str(loc["id"]), "nome": loc["nome"], "cidade": cidade,
                    "uf": uf or None, "nivel": loc["nivel"]["id"],
                    "geral": {c: {} for _, c, _ in VARIAVEIS}, "grupos": {}})
                if cat_id == GERAL:
                    destino = local["geral"]
                else:
                    nome = re.sub(r"^\d+\.", "", cat_nome)
                    destino = local["grupos"].setdefault(
                        cat_id, {"nome": nome, **{c: {} for _, c, _ in VARIAVEIS}})
                for periodo_bruto, valor_bruto in serie["serie"].items():
                    valor = _numero(valor_bruto)
                    if valor is None:
                        continue
                    periodo = _periodo(periodo_bruto)
                    destino[chave][periodo] = valor
                    periodos.add(periodo)
    brasil = locais.pop("1", None)
    if brasil is None or not periodos:
        raise ValueError("resposta do SIDRA sem o Brasil ou sem períodos")
    areas = sorted(locais.values(), key=lambda a: a["cidade"])
    for area in areas:
        area["slug"] = slug_area(area["cidade"])
    competencia = max(brasil["geral"]["mensal"])
    dados = {"fonte": FONTE, "tabela_sidra": 7060, "classificacao": 315,
             "variaveis": {v: nome for v, _, nome in VARIAVEIS},
             "competencia": competencia, "coletado_em": coletado_em,
             "periodos": sorted(periodos), "brasil": brasil, "areas": areas}
    validar(dados)
    return dados


def validar(dados: dict) -> None:
    """O retrato só substitui o guardado se estiver completo na competência:
    todas as áreas e todos os grupos com variação do mês e de 12 meses."""
    comp = dados["competencia"]
    if len(dados["areas"]) < 10:
        raise ValueError(f"só {len(dados['areas'])} áreas na resposta do SIDRA")
    for local in [dados["brasil"], *dados["areas"]]:
        for campo in ("mensal", "acumulada_ano", "acumulada_12_meses", "peso"):
            if comp not in local["geral"][campo]:
                raise ValueError(f"{local['nome']} sem {campo} em {comp}")
        if len(local["grupos"]) != len(GRUPOS):
            raise ValueError(f"{local['nome']} com {len(local['grupos'])} grupos, esperado {len(GRUPOS)}")
        for grupo in local["grupos"].values():
            for campo in ("mensal", "acumulada_ano", "acumulada_12_meses", "peso"):
                if comp not in grupo[campo]:
                    raise ValueError(f"{local['nome']}, {grupo['nome']} sem {campo} em {comp}")


def _sem_data(dados: dict) -> dict:
    return {k: v for k, v in dados.items() if k != "coletado_em"}


def coletar() -> dict:
    """Busca na API e grava o retrato. Sem mudança de conteúdo, não toca nos
    arquivos (a data da coleta continua a do retrato atual). Em falha de
    rede ou resposta incompleta, mantém o retrato guardado."""
    try:
        dados = normalizar(consultar(), date.today().isoformat())
    except Exception as exc:  # rede fora ou API instável: usa o último guardado
        print(f"[aviso] IPCA por região e grupo: coleta falhou ({exc}); usando {ARQUIVO.name} guardado.")
        return carregar()
    if ARQUIVO.exists():
        guardado = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        if _sem_data(guardado) == _sem_data(dados):
            print(f"IPCA por região e grupo sem mudança (competência {dados['competencia']}).")
            return guardado
    texto = json.dumps(dados, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    for arq in (ARQUIVO, ESPELHO):
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(texto, encoding="utf-8")
    print(f"IPCA por região e grupo coletado: competência {dados['competencia']}, "
          f"{len(dados['areas'])} áreas.")
    return dados


def carregar() -> dict:
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


# ------------------------------------------------------------------- derivados
def contribuicao(variacao: float, peso: float) -> float:
    """Contribuição do grupo para a variação do índice geral, em pontos
    percentuais: variação vezes peso, dividido por 100."""
    return variacao * peso / 100


def grupos_ordenados(local: dict, competencia: str) -> list[dict]:
    """Os nove grupos de um local na competência, da maior contribuição para
    a menor, com variação, peso e acumulados."""
    linhas = []
    for cat_id, nome in GRUPOS:
        g = local["grupos"][cat_id]
        linhas.append({"id": cat_id, "nome": nome,
                       "mensal": g["mensal"][competencia],
                       "acumulada_ano": g["acumulada_ano"][competencia],
                       "acumulada_12_meses": g["acumulada_12_meses"][competencia],
                       "peso": g["peso"][competencia],
                       "contribuicao": contribuicao(g["mensal"][competencia],
                                                    g["peso"][competencia])})
    return sorted(linhas, key=lambda l: l["contribuicao"], reverse=True)


def ranking(dados: dict, campo: str) -> list[dict]:
    """Áreas ordenadas pelo campo do índice geral ('mensal' ou
    'acumulada_12_meses'), da maior variação para a menor."""
    comp = dados["competencia"]
    linhas = [{"area": a, "valor": a["geral"][campo][comp]} for a in dados["areas"]]
    linhas.sort(key=lambda l: l["valor"], reverse=True)
    for i, linha in enumerate(linhas, 1):
        linha["posicao"] = i
    return linhas


def posicao(dados: dict, area: dict, campo: str = "mensal") -> int:
    return next(l["posicao"] for l in ranking(dados, campo) if l["area"]["id"] == area["id"])


# ------------------------------------------------------------------ formatação
def pct(v: float, casas: int = 2) -> str:
    return fmt_num(v, casas).replace("-", "−") + "%"


def pp(v: float, casas: int = 2) -> str:
    """Pontos percentuais com sinal, para diferenças e contribuições."""
    if round(v, casas) == 0:
        return f"{fmt_num(0, casas)} p.p."
    sinal = "+" if v > 0 else "−"
    return f"{sinal}{fmt_num(abs(v), casas)} p.p."


def competencia_txt(comp: str) -> str:
    ano, mes = comp.split("-")
    return f"{MESES[int(mes) - 1]} de {ano}"


def data_br(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d/%m/%Y")


def nome_area(area: dict) -> str:
    return f"{area['cidade']} ({area['uf']})" if area["uf"] else area["cidade"]


def tipo_area(area: dict) -> str:
    if area["nivel"] == "N7":
        return f"região metropolitana de {area['cidade']}"
    return f"município de {area['cidade']}"


def artigo_area(area: dict) -> str:
    return "a" if area["nivel"] == "N7" else "o"


def url_area(area: dict) -> str:
    return f"{BASE_URL}/indicadores/{area['slug']}/"


def comparacao(diferenca: float, referencia: str) -> str:
    """'0,14 p.p. acima do IPCA nacional' e variantes, sem forçar leitura
    quando a diferença some no arredondamento."""
    if round(diferenca, 2) == 0:
        return f"igual ao {referencia} no arredondamento de duas casas"
    lado = "acima" if diferenca > 0 else "abaixo"
    return f"{fmt_num(abs(diferenca), 2)} p.p. {lado} do {referencia}"


# ---------------------------------------------------------------------- blocos
def rodape() -> str:
    return f"""
</main>
<footer>Dados: IPCA produzido pelo Instituto Brasileiro de Geografia e Estatística (IBGE), obtidos na
<a href="{SIDRA_URL}">tabela 7060 do SIDRA</a> pela API de agregados do IBGE, sem alteração dos valores.
O retrato usado nesta página está em <a href="{JSON_URL}">ipca_regiao_grupo.json</a> e a série histórica
versionada fica no <a href="https://github.com/iosbilario/observatorio-taxas">GitHub</a>.
Conteúdo informativo, sem caráter de recomendação financeira.
</footer>
</div></body></html>
"""


def fonte_html(dados: dict) -> str:
    comp = competencia_txt(dados["competencia"])
    return (f'<section class="card" aria-labelledby="fonte-t"><h2 id="fonte-t">Fonte e método</h2>'
            f'<p>Todos os números desta página são do IBGE, da <a href="{SIDRA_URL}">tabela 7060 do SIDRA</a>, '
            f'competência de {comp}, coletados em {data_br(dados["coletado_em"])} pela API de agregados do IBGE. '
            f'As variáveis são a variação mensal (63), a acumulada no ano (69), a acumulada em 12 meses (2265) e o '
            f'peso mensal (66), na classificação 315, que separa o índice geral dos nove grupos de despesas. '
            f'O IPCA mede a variação de preços para famílias com renda de 1 a 40 salários mínimos.</p>'
            f'<p>O retrato completo, com os {len(dados["periodos"])} meses guardados, está em '
            f'<a href="{JSON_URL}">ipca_regiao_grupo.json</a>. Os termos de uso são os do IBGE, como nas demais '
            f'séries do instituto publicadas aqui: o Observatório declara a fonte e não relicencia a série '
            f'(<a href="{bi.LICENCA_DADOS_URL}">licenças dos dados</a>). Para o índice nacional, veja o '
            f'<a href="{IPCA_URL}">IPCA do mês</a> e o <a href="{IPCA12_URL}">IPCA acumulado em 12 meses</a>.</p>'
            f'</section>')


def dataset_ld(url: str, nome: str, descricao: str, dados: dict, valor: float,
               palavras: list[str]) -> str:
    return jsonld_script({
        "@context": "https://schema.org", "@type": "Dataset", "@id": f"{url}#dataset",
        "name": nome, "description": descricao, "url": url, "inLanguage": "pt-BR",
        "isAccessibleForFree": True, "keywords": palavras,
        "creator": {"@type": "Organization",
                    "name": "Instituto Brasileiro de Geografia e Estatística",
                    "url": "https://www.ibge.gov.br/"},
        "publisher": {"@type": "Organization", "name": "Observatório de Taxas",
                      "url": f"{BASE_URL}/"},
        "provider": {"@type": "Organization",
                     "name": "Instituto Brasileiro de Geografia e Estatística",
                     "url": "https://www.ibge.gov.br/"},
        "spatialCoverage": {"@type": "Place", "name": "Brasil"},
        "license": bi.LICENCA_DADOS_URL,
        "temporalCoverage": f"{dados['periodos'][0]}/{dados['competencia']}",
        "dateModified": dados["coletado_em"],
        "variableMeasured": {"@type": "PropertyValue", "name": "IPCA - Variação mensal",
                             "unitText": "%", "value": valor},
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": JSON_URL},
            {"@type": "DataDownload", "encodingFormat": "text/html",
             "contentUrl": SIDRA_URL},
        ],
        "isPartOf": {"@id": bi.WEBSITE_ID if hasattr(bi, "WEBSITE_ID") else f"{BASE_URL}/#website"},
    })


def kpis_html(pares: list[tuple[str, str]]) -> str:
    itens = "".join(f'<div class="kpi"><span>{bi.e(r)}</span><strong>{bi.e(v)}</strong></div>'
                    for r, v in pares)
    return f'<div class="kpis">{itens}</div>'


def tabela_html(titulo_id: str, titulo: str, cabecalho: list[str], linhas: list[str],
                nota: str = "") -> str:
    th = "".join(f'<th scope="col">{bi.e(c)}</th>' for c in cabecalho)
    nota_html = f'<p class="mut">{nota}</p>' if nota else ""
    return (f'<section class="card" aria-labelledby="{titulo_id}"><h2 id="{titulo_id}">{bi.e(titulo)}</h2>'
            f'<div class="tabela-rolagem" role="region" aria-labelledby="{titulo_id}" tabindex="0">'
            f'<table class="tabela-hub"><caption>{bi.e(titulo)}</caption><thead><tr>{th}</tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody></table></div>{nota_html}</section>')


def links_html(itens: list[tuple[str, str]]) -> str:
    pills = "".join(f'<a class="pill" href="{u}">{bi.e(t)}</a>' for t, u in itens)
    return (f'<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Continue pelo IPCA</h2>'
            f'<p>{pills}</p></section>')


# ------------------------------------------------------------------- páginas
def pagina_regiao(dados: dict) -> str:
    comp = dados["competencia"]
    comp_txt = competencia_txt(comp)
    brasil = dados["brasil"]["geral"]
    br_mes, br_12 = brasil["mensal"][comp], brasil["acumulada_12_meses"][comp]
    rank_mes = ranking(dados, "mensal")
    rank_12 = ranking(dados, "acumulada_12_meses")
    maior, menor = rank_mes[0], rank_mes[-1]
    maior12, menor12 = rank_12[0], rank_12[-1]
    acima = sum(1 for l in rank_mes if l["valor"] > br_mes)
    n = len(dados["areas"])
    n_metro = sum(1 for a in dados["areas"] if a["nivel"] == "N7")
    n_mun = n - n_metro

    title = bi.titulo_curto(f"IPCA por região hoje: {comp_txt}",
                            [" | Observatório de Taxas", ""])
    desc = (f"IPCA de {comp_txt} nas {n} áreas de coleta do IBGE: maior variação em "
            f"{nome_area(maior['area'])}, {pct(maior['valor'])} no mês, e menor em "
            f"{nome_area(menor['area'])}, {pct(menor['valor'])}. Ranking do mês e de 12 meses, "
            f"com o IPCA nacional de {pct(br_mes)} para comparar. Fonte: IBGE, SIDRA tabela 7060.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Indicadores", bi.HUB_URL),
                                     ("IPCA por região", REGIAO_URL)])
    perguntas = [
        (f"Qual região teve a maior inflação em {comp_txt}?",
         f"{nome_area(maior['area'])}, com IPCA de {pct(maior['valor'])} no mês, contra {pct(br_mes)} "
         f"do índice nacional. A menor variação foi em {nome_area(menor['area'])}, {pct(menor['valor'])}. "
         f"Os números são do IBGE, tabela 7060 do SIDRA, coletados em {data_br(dados['coletado_em'])}."),
        ("O IPCA por região é o IPCA do estado?",
         f"Não. O IBGE coleta preços em {n} áreas: {n_metro} regiões metropolitanas e {n_mun} municípios. "
         "O número de São Paulo, por exemplo, é o da região metropolitana de São Paulo, não o do estado "
         "inteiro. O IPCA nacional é a média ponderada dessas áreas, com pesos que o IBGE define pela "
         "participação de cada área no consumo das famílias."),
        ("Por que a inflação muda de uma região para outra?",
         "Porque os preços coletados e os pesos de cada item no orçamento das famílias mudam de área para "
         "área. Um reajuste de tarifa de transporte ou de energia pesa numa área e não em outra, e o mesmo "
         "alimento pode subir mais num lugar do que no outro no mesmo mês."),
        ("Onde baixar os dados?",
         f"O retrato usado nesta página está em {JSON_URL}, com os {len(dados['periodos'])} meses guardados. "
         f"A fonte original é a tabela 7060 do SIDRA, em {SIDRA_URL}."),
    ]
    jsonld = (dataset_ld(REGIAO_URL, f"IPCA por área de coleta, {comp_txt} (SIDRA 7060)",
                         f"Variação mensal, acumulada no ano e em 12 meses e peso do IPCA nas {n} áreas "
                         f"de coleta do IBGE, competência de {comp_txt}, coletado em "
                         f"{data_br(dados['coletado_em'])}.",
                         dados, br_mes,
                         ["IPCA por região", "inflação por cidade", "IPCA regional", "SIDRA 7060"])
              + "\n" + faq_ld(REGIAO_URL, title, crumb_ld, perguntas)
              + "\n" + jsonld_script({"@context": "https://schema.org", **crumb_ld}))

    linhas_mes = []
    for l in rank_mes:
        a = l["area"]
        g = a["geral"]
        linhas_mes.append(
            f'<tr><td class="num">{l["posicao"]}</td>'
            f'<td><a href="{url_area(a)}">{bi.e(nome_area(a))}</a></td>'
            f'<td class="num">{pct(l["valor"])}</td>'
            f'<td class="num">{pp(l["valor"] - br_mes)}</td>'
            f'<td class="num">{pct(g["acumulada_ano"][comp])}</td>'
            f'<td class="num">{pct(g["acumulada_12_meses"][comp])}</td></tr>')
    linhas_12 = []
    for l in rank_12:
        a = l["area"]
        linhas_12.append(
            f'<tr><td class="num">{l["posicao"]}</td>'
            f'<td><a href="{url_area(a)}">{bi.e(nome_area(a))}</a></td>'
            f'<td class="num">{pct(l["valor"])}</td>'
            f'<td class="num">{pp(l["valor"] - br_12)}</td>'
            f'<td class="num">{pct(a["geral"]["mensal"][comp])}</td></tr>')

    leitura = (
        f"<p>Em {comp_txt}, {acima} das {n} áreas ficaram acima do IPCA nacional de {pct(br_mes)} no mês. "
        f"A distância entre a maior e a menor variação foi de {fmt_num(maior['valor'] - menor['valor'], 2)} "
        f"p.p., de {pct(menor['valor'])} em {nome_area(menor['area'])} a {pct(maior['valor'])} em "
        f"{nome_area(maior['area'])}. Em 12 meses, a maior inflação acumulada é a de "
        f"{nome_area(maior12['area'])}, {pct(maior12['valor'])}, e a menor é a de "
        f"{nome_area(menor12['area'])}, {pct(menor12['valor'])}, contra {pct(br_12)} no país.</p>"
        f"<p>O IPCA nacional é a média ponderada das áreas, com pesos definidos pelo IBGE pela "
        f"participação de cada área no consumo das famílias. É por isso que o índice do país anda "
        f"mais perto do resultado das áreas de maior peso, mesmo quando uma área pequena tem a maior "
        f"variação do mês. A tabela 7060 não publica o peso de cada área no índice nacional, então "
        f"esta página não mostra esse número.</p>")

    corpo = f"""<article>
<h1>IPCA por região</h1>
<section class="resposta-rapida" aria-label="Resposta rápida">
<span class="rotulo">Resposta rápida</span>
<p class="lead">Em {comp_txt}, o IPCA nacional foi de <strong>{pct(br_mes)}</strong> no mês e {pct(br_12)} em 12 meses.
Entre as {n} áreas de coleta do IBGE, a maior variação do mês foi em {nome_area(maior['area'])},
{pct(maior['valor'])}, e a menor em {nome_area(menor['area'])}, {pct(menor['valor'])}.
Fonte: IBGE, SIDRA tabela 7060, coletado em {data_br(dados['coletado_em'])}.</p>
</section>
{kpis_html([("IPCA nacional no mês", pct(br_mes)), ("IPCA nacional em 12 meses", pct(br_12)),
            (f"Maior no mês: {maior['area']['cidade']}", pct(maior['valor'])),
            (f"Menor no mês: {menor['area']['cidade']}", pct(menor['valor']))])}
<section class="card" aria-labelledby="leitura-t"><h2 id="leitura-t">Leitura do mês</h2>
{leitura}</section>
{tabela_html("rank-mes-t", f"Ranking do mês: {comp_txt}",
             ["Posição", "Área de coleta", "No mês", "Contra o Brasil", "No ano", "Em 12 meses"],
             linhas_mes,
             "Posição pela variação do mês, da maior para a menor. Clique numa área para ver o histórico "
             "dela e os grupos que puxaram o índice por lá.")}
{tabela_html("rank-12-t", "Ranking em 12 meses",
             ["Posição", "Área de coleta", "Em 12 meses", "Contra o Brasil", "No mês"], linhas_12,
             f"Posição pela variação acumulada em 12 meses até {comp_txt}.")}
{fonte_html(dados)}
{faq_html(perguntas)}
{links_html([("IPCA por grupo de despesas", GRUPO_URL), ("IPCA nacional do mês", IPCA_URL),
             ("IPCA acumulado em 12 meses", IPCA12_URL), ("Todos os indicadores", bi.HUB_URL)])}
</article>"""
    return com_acordeao(bi.head(title, desc, REGIAO_URL, jsonld, crumb_html) + corpo + rodape())


def pagina_grupo(dados: dict) -> str:
    comp = dados["competencia"]
    comp_txt = competencia_txt(comp)
    brasil = dados["brasil"]
    geral = brasil["geral"]
    br_mes = geral["mensal"][comp]
    br_12 = geral["acumulada_12_meses"][comp]
    grupos = grupos_ordenados(brasil, comp)
    maior_contrib = grupos[0]
    menor_contrib = grupos[-1]
    maior_var = max(grupos, key=lambda g: g["mensal"])
    soma = sum(g["contribuicao"] for g in grupos)
    negativos = [g for g in grupos if g["contribuicao"] < 0]

    title = bi.titulo_curto(f"IPCA por grupo hoje: {comp_txt}",
                            [" | Observatório de Taxas", ""])
    desc = (f"IPCA de {comp_txt} por grupo de despesas: {maior_contrib['nome'].lower()} foi o grupo que "
            f"mais puxou o índice, com contribuição de {pp(maior_contrib['contribuicao'], 3)}, e o IPCA "
            f"nacional fechou em {pct(br_mes)} no mês. Variação, peso e contribuição dos nove grupos. "
            f"Fonte: IBGE, SIDRA tabela 7060.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Indicadores", bi.HUB_URL),
                                     ("IPCA por grupo", GRUPO_URL)])
    perguntas = [
        (f"O que mais puxou a inflação em {comp_txt}?",
         f"O grupo {maior_contrib['nome'].lower()}, que variou {pct(maior_contrib['mensal'])} no mês e, com "
         f"peso de {pct(maior_contrib['peso'])} no orçamento, contribuiu com "
         f"{pp(maior_contrib['contribuicao'], 3)} para o IPCA de {pct(br_mes)}. Números do IBGE, tabela "
         f"7060 do SIDRA, coletados em {data_br(dados['coletado_em'])}."),
        ("Como a contribuição de um grupo é calculada?",
         "Multiplicando a variação mensal do grupo pelo peso dele e dividindo por 100. O resultado sai em "
         "pontos percentuais e mostra quantos pontos do IPCA do mês vieram daquele grupo. A soma das "
         "contribuições dos nove grupos fecha com a variação do índice geral, a menos de arredondamento."),
        ("Qual é a diferença entre variação e contribuição?",
         "A variação diz quanto os preços do grupo subiram ou caíram. A contribuição junta a variação com o "
         "peso do grupo no orçamento das famílias, então um grupo pequeno com alta forte pode contribuir "
         "menos do que um grupo grande com alta moderada."),
        ("Onde baixar os dados?",
         f"O retrato usado nesta página está em {JSON_URL}. A fonte original é a tabela 7060 do SIDRA, "
         f"em {SIDRA_URL}."),
    ]
    jsonld = (dataset_ld(GRUPO_URL, f"IPCA por grupo de despesas, {comp_txt} (SIDRA 7060)",
                         f"Variação mensal, acumulada no ano e em 12 meses, peso e contribuição dos nove "
                         f"grupos de despesas do IPCA no Brasil, competência de {comp_txt}, coletado em "
                         f"{data_br(dados['coletado_em'])}.",
                         dados, br_mes,
                         ["IPCA por grupo", "grupos de despesas", "contribuição para o IPCA",
                          "SIDRA 7060"])
              + "\n" + faq_ld(GRUPO_URL, title, crumb_ld, perguntas)
              + "\n" + jsonld_script({"@context": "https://schema.org", **crumb_ld}))

    linhas = []
    for g in grupos:
        linhas.append(
            f'<tr><td>{bi.e(g["nome"])}</td>'
            f'<td class="num">{pct(g["mensal"])}</td>'
            f'<td class="num">{pct(g["peso"])}</td>'
            f'<td class="num">{pp(g["contribuicao"], 3)}</td>'
            f'<td class="num">{pct(g["acumulada_ano"])}</td>'
            f'<td class="num">{pct(g["acumulada_12_meses"])}</td></tr>')
    linhas.append(
        f'<tr><td><strong>Índice geral</strong></td>'
        f'<td class="num"><strong>{pct(br_mes)}</strong></td>'
        f'<td class="num">{pct(geral["peso"][comp])}</td>'
        f'<td class="num">{pp(soma, 3)}</td>'
        f'<td class="num">{pct(geral["acumulada_ano"][comp])}</td>'
        f'<td class="num">{pct(br_12)}</td></tr>')

    if negativos:
        segurou = (f"Do outro lado, {', '.join(g['nome'].lower() for g in negativos)} "
                   f"{'segurou' if len(negativos) == 1 else 'seguraram'} o índice, com contribuição "
                   f"negativa. A maior queda de contribuição foi a de {menor_contrib['nome'].lower()}, "
                   f"{pp(menor_contrib['contribuicao'], 3)}")
    else:
        segurou = "Nenhum grupo teve contribuição negativa no mês."
    leitura = (
        f"<p>O IPCA de {comp_txt} foi de {pct(br_mes)}. Quem mais puxou foi "
        f"{maior_contrib['nome'].lower()}, com variação de {pct(maior_contrib['mensal'])} e contribuição de "
        f"{pp(maior_contrib['contribuicao'], 3)}. A conta é direta: {pct(maior_contrib['mensal'])} vezes o "
        f"peso de {pct(maior_contrib['peso'])}, dividido por 100. {segurou}</p>"
        f"<p>A maior variação de preço do mês foi a de {maior_var['nome'].lower()}, "
        f"{pct(maior_var['mensal'])}, que nem sempre é o grupo de maior contribuição, porque o peso de cada "
        f"grupo no orçamento muda o tamanho do efeito. Somando as contribuições dos nove grupos, o resultado "
        f"é {pp(soma, 3)}, contra {pct(br_mes)} do índice geral publicado pelo IBGE. A diferença é o "
        f"arredondamento dos valores que a API entrega.</p>")

    corpo = f"""<article>
<h1>IPCA por grupo de despesas</h1>
<section class="resposta-rapida" aria-label="Resposta rápida">
<span class="rotulo">Resposta rápida</span>
<p class="lead">Em {comp_txt}, o IPCA nacional foi de <strong>{pct(br_mes)}</strong> no mês e {pct(br_12)} em 12 meses.
O grupo que mais contribuiu foi {maior_contrib['nome'].lower()}, com {pp(maior_contrib['contribuicao'], 3)}.
Fonte: IBGE, SIDRA tabela 7060, coletado em {data_br(dados['coletado_em'])}.</p>
</section>
{kpis_html([("IPCA no mês", pct(br_mes)), ("IPCA em 12 meses", pct(br_12)),
            (f"Maior contribuição: {maior_contrib['nome']}", pp(maior_contrib['contribuicao'], 3)),
            (f"Maior variação: {maior_var['nome']}", pct(maior_var['mensal']))])}
<section class="card" aria-labelledby="leitura-t"><h2 id="leitura-t">Leitura do mês</h2>
{leitura}</section>
{tabela_html("grupos-t", f"Os nove grupos em {comp_txt}",
             ["Grupo", "No mês", "Peso", "Contribuição", "No ano", "Em 12 meses"], linhas,
             "Grupos ordenados pela contribuição para o IPCA do mês, da maior para a menor. "
             "Contribuição calculada aqui: variação vezes peso, dividido por 100.")}
{fonte_html(dados)}
{faq_html(perguntas)}
{links_html([("IPCA por região", REGIAO_URL), ("IPCA nacional do mês", IPCA_URL),
             ("IPCA acumulado em 12 meses", IPCA12_URL), ("Todos os indicadores", bi.HUB_URL)])}
</article>"""
    return com_acordeao(bi.head(title, desc, GRUPO_URL, jsonld, crumb_html) + corpo + rodape())


def pagina_area(dados: dict, area: dict) -> str:
    comp = dados["competencia"]
    comp_txt = competencia_txt(comp)
    periodos = dados["periodos"]
    anterior = periodos[-2] if len(periodos) > 1 else comp
    g, br = area["geral"], dados["brasil"]["geral"]
    mes, mes12 = g["mensal"][comp], g["acumulada_12_meses"][comp]
    ano = g["acumulada_ano"][comp]
    br_mes, br_12 = br["mensal"][comp], br["acumulada_12_meses"][comp]
    pos = posicao(dados, area)
    pos12 = posicao(dados, area, "acumulada_12_meses")
    n = len(dados["areas"])
    prep = PREPOSICAO.get(area["cidade"], "em")
    grupos = grupos_ordenados(area, comp)
    maior_contrib, menor_contrib = grupos[0], grupos[-1]
    url = url_area(area)

    title = bi.titulo_curto(f"IPCA {prep} {area['cidade']} hoje: {pct(mes)}",
                            [f" ({comp_txt}) | Observatório de Taxas", f" ({comp_txt})",
                             " | Observatório de Taxas", ""])
    desc = (f"IPCA {prep} {area['cidade']} ({area['uf']}) de {comp_txt}: {pct(mes)} no mês e {pct(mes12)} "
            f"em 12 meses, contra {pct(br_mes)} e {pct(br_12)} no Brasil. Posição {pos} de {n} áreas no mês, "
            f"grupos que puxaram o índice e histórico de {len(periodos)} meses. Fonte: IBGE, SIDRA tabela 7060.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Indicadores", bi.HUB_URL),
                                     ("IPCA por região", REGIAO_URL),
                                     (f"IPCA {prep} {area['cidade']}", url)])
    perguntas = [
        (f"Qual foi o IPCA {prep} {area['cidade']} em {comp_txt}?",
         f"{pct(mes)} no mês e {pct(mes12)} em 12 meses, segundo o IBGE (tabela 7060 do SIDRA, coletado em "
         f"{data_br(dados['coletado_em'])}). No Brasil, o IPCA foi de {pct(br_mes)} no mês e {pct(br_12)} "
         f"em 12 meses."),
        (f"Esse número vale para o estado de {area['uf']} inteiro?",
         f"Não. A área de coleta do IBGE é {artigo_area(area)} {tipo_area(area)}, e é só dela que este número fala. "
         f"O IPCA nacional é a média ponderada das {n} áreas de coleta do país."),
        (f"O que mais puxou a inflação {prep} {area['cidade']} no mês?",
         f"O grupo {maior_contrib['nome'].lower()}, com variação de {pct(maior_contrib['mensal'])} e "
         f"contribuição de {pp(maior_contrib['contribuicao'], 3)} para o índice da área. A tabela de grupos "
         f"desta página mostra os nove, com peso e contribuição de cada um."),
        ("Onde baixar os dados?",
         f"O retrato usado nesta página está em {JSON_URL}. A fonte original é a tabela 7060 do SIDRA, "
         f"em {SIDRA_URL}."),
    ]
    jsonld = (dataset_ld(url, f"IPCA {prep} {area['cidade']} ({area['uf']}), {comp_txt} (SIDRA 7060)",
                         f"Variação mensal, acumulada no ano e em 12 meses e peso do IPCA na área "
                         f"de coleta de {area['cidade']} ({tipo_area(area)}), competência de {comp_txt}, coletado em "
                         f"{data_br(dados['coletado_em'])}.",
                         dados, mes,
                         [f"IPCA {area['cidade']}", f"inflação {area['cidade']}",
                          f"IPCA {area['uf']}", "SIDRA 7060"])
              + "\n" + faq_ld(url, title, crumb_ld, perguntas)
              + "\n" + jsonld_script({"@context": "https://schema.org", **crumb_ld}))

    mes_ant = g["mensal"].get(anterior)
    ritmo = ""
    if mes_ant is not None and anterior != comp:
        if round(mes - mes_ant, 2) > 0:
            ritmo = (f" O ritmo acelerou em relação a {competencia_txt(anterior)}, quando a área tinha "
                     f"registrado {pct(mes_ant)}.")
        elif round(mes - mes_ant, 2) < 0:
            ritmo = (f" O ritmo desacelerou em relação a {competencia_txt(anterior)}, quando a área tinha "
                     f"registrado {pct(mes_ant)}.")
        else:
            ritmo = (f" O ritmo ficou igual ao de {competencia_txt(anterior)}, que também tinha fechado "
                     f"em {pct(mes_ant)}.")
    leitura = (
        f"<p>Em {comp_txt}, a inflação {prep} {area['cidade']} ficou {comparacao(mes - br_mes, 'IPCA nacional')} "
        f"no mês e {comparacao(mes12 - br_12, 'acumulado nacional')} em 12 meses. Na comparação entre as {n} "
        f"áreas de coleta, {area['cidade']} ficou na posição {pos} do ranking do mês, contando da maior "
        f"variação para a menor, e na posição {pos12} no ranking de 12 meses.{ritmo}</p>"
        f"<p>Quem mais puxou o índice da área foi {maior_contrib['nome'].lower()}, com variação de "
        f"{pct(maior_contrib['mensal'])}, peso de {pct(maior_contrib['peso'])} no orçamento local e "
        f"contribuição de {pp(maior_contrib['contribuicao'], 3)}. Na outra ponta, "
        f"{menor_contrib['nome'].lower()} contribuiu com {pp(menor_contrib['contribuicao'], 3)}.</p>")

    linhas_grupos = [
        f'<tr><td>{bi.e(gr["nome"])}</td><td class="num">{pct(gr["mensal"])}</td>'
        f'<td class="num">{pct(gr["peso"])}</td><td class="num">{pp(gr["contribuicao"], 3)}</td>'
        f'<td class="num">{pct(gr["acumulada_12_meses"])}</td></tr>' for gr in grupos]

    linhas_hist = []
    for periodo in reversed(periodos):
        def cel(local_geral: dict, campo: str) -> str:
            v = local_geral[campo].get(periodo)
            return pct(v) if v is not None else "sem dado"
        linhas_hist.append(
            f'<tr><td>{competencia_txt(periodo)}</td>'
            f'<td class="num">{cel(g, "mensal")}</td>'
            f'<td class="num">{cel(br, "mensal")}</td>'
            f'<td class="num">{cel(g, "acumulada_12_meses")}</td>'
            f'<td class="num">{cel(br, "acumulada_12_meses")}</td></tr>')

    outras = [(f"IPCA {PREPOSICAO.get(a['cidade'], 'em')} {a['cidade']}", url_area(a))
              for a in dados["areas"] if a["id"] != area["id"]]

    corpo = f"""<article>
<h1>IPCA {prep} {bi.e(area['cidade'])} hoje</h1>
<section class="resposta-rapida" aria-label="Resposta rápida">
<span class="rotulo">Resposta rápida</span>
<p class="lead">O IPCA {prep} {bi.e(area['cidade'])} ({area['uf']}) foi de <strong>{pct(mes)}</strong> em {comp_txt} e
{pct(mes12)} em 12 meses, contra {pct(br_mes)} e {pct(br_12)} no Brasil. A área de coleta é {artigo_area(area)} {tipo_area(area)}, uma das {n}
áreas de coleta do IBGE. Fonte: IBGE, SIDRA tabela 7060, coletado em {data_br(dados['coletado_em'])}.</p>
</section>
{kpis_html([("No mês", pct(mes)), ("Em 12 meses", pct(mes12)), (f"Acumulado em {comp[:4]}", pct(ano)),
            ("Posição no mês", f"{pos} de {n}"), ("Posição em 12 meses", f"{pos12} de {n}")])}
<section class="card" aria-labelledby="leitura-t"><h2 id="leitura-t">Leitura do mês</h2>
{leitura}</section>
{tabela_html("grupos-t", f"Grupos de despesas {prep} {area['cidade']} em {comp_txt}",
             ["Grupo", "No mês", "Peso local", "Contribuição", "Em 12 meses"], linhas_grupos,
             "Grupos ordenados pela contribuição para o IPCA da área no mês. Contribuição calculada "
             "aqui: variação vezes peso, dividido por 100.")}
{tabela_html("hist-t", f"Histórico recente: {area['cidade']} e Brasil",
             ["Competência", f"{area['cidade']} no mês", "Brasil no mês",
              f"{area['cidade']} em 12 meses", "Brasil em 12 meses"], linhas_hist,
             f"Os {len(periodos)} meses guardados no retrato, do mais recente para o mais antigo.")}
{fonte_html(dados)}
{faq_html(perguntas)}
{links_html([("IPCA por região: ranking completo", REGIAO_URL),
             ("IPCA por grupo de despesas", GRUPO_URL), ("IPCA nacional do mês", IPCA_URL),
             ("IPCA acumulado em 12 meses", IPCA12_URL)])}
<section class="card" aria-labelledby="outras-t"><h2 id="outras-t">IPCA nas outras áreas</h2>
<p>{''.join(f'<a class="pill" href="{u}">{bi.e(t)}</a>' for t, u in outras)}</p></section>
</article>"""
    return com_acordeao(bi.head(title, desc, url, jsonld, crumb_html) + corpo + rodape())


def bloco_na_pagina_nacional() -> str:
    """Seção que a página do IPCA nacional (e a de 12 meses) mostra apontando
    para região e grupo, com os destaques da competência. Lê só o retrato
    guardado. Sem retrato, devolve os links secos."""
    try:
        dados = carregar()
    except (OSError, ValueError):
        dados = None
    if not dados:
        texto = ("O mesmo índice, aberto por área de coleta e por grupo de despesas, está nas páginas "
                 "de região e de grupo.")
    else:
        comp_txt = competencia_txt(dados["competencia"])
        rank = ranking(dados, "mensal")
        maior, menor = rank[0], rank[-1]
        grupo = grupos_ordenados(dados["brasil"], dados["competencia"])[0]
        texto = (f"Em {comp_txt}, a maior variação entre as {len(dados['areas'])} áreas de coleta do IBGE "
                 f"foi em {nome_area(maior['area'])}, {pct(maior['valor'])}, e a menor em "
                 f"{nome_area(menor['area'])}, {pct(menor['valor'])}. Por grupo de despesas, quem mais "
                 f"contribuiu para o índice nacional foi {grupo['nome'].lower()}, com "
                 f"{pp(grupo['contribuicao'], 3)} Fonte: IBGE, SIDRA tabela 7060, coletado em "
                 f"{data_br(dados['coletado_em'])}.")
    return ('<section class="card" aria-labelledby="regiao-grupo-t">'
            '<h2 id="regiao-grupo-t">IPCA por região e por grupo</h2>'
            f'<p>{bi.e(texto)}</p>'
            f'<p><a class="pill" href="{REGIAO_URL}">IPCA por região</a>'
            f'<a class="pill" href="{GRUPO_URL}">IPCA por grupo de despesas</a></p></section>')


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if "--coletar" in argv:
        coletar()
        return
    dados = carregar()
    validar(dados)
    paginas = [(OUT_DIR / "ipca-por-regiao" / "index.html", pagina_regiao(dados)),
               (OUT_DIR / "ipca-por-grupo" / "index.html", pagina_grupo(dados))]
    paginas += [(OUT_DIR / a["slug"] / "index.html", pagina_area(dados, a))
                for a in dados["areas"]]
    for caminho, html in paginas:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(html, encoding="utf-8")
    print(f"Geradas {len(paginas)} páginas de IPCA por região e grupo "
          f"(competência {dados['competencia']}).")


if __name__ == "__main__":
    main()
