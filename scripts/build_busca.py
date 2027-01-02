#!/usr/bin/env python3
"""Gera o índice da busca global (docs/data/busca.json).

A busca do header é uma paleta de comando (padrão do Refy Design,
aprovado pelo dono em 29/12/2026): o gatilho mora nos partials de
navegação, o comportamento em docs/busca.js e os estilos em
docs/nav.css. Nada disso funciona sem um índice, e o índice não é
uma lista mantida à mão: ele nasce das mesmas fontes que geram as
páginas, para nunca ficar para trás quando uma série, calculadora
ou notícia nova entra no ar.

Fontes:
  - séries: config.yml (nome e grupo), scripts/build_indicadores.py
    (PAGINAS: slug, formato do valor e os termos de busca que a
    própria página declara em "outros") e o histórico em data/
    (último valor e competência), com nome e formato em inglês de
    scripts/build_en.py (SERIES_EN, UNIDADE_EN);
  - calculadoras: a lista `itens` do hub em
    scripts/build_calculadoras.py (url, nome e descrição), lida por
    AST da fonte, como o sync_nav lê os slugs de build_indicadores;
  - páginas e seções principais: lista curta e explícita abaixo
    (PAGINAS_FIXAS), porque são meia dúzia e não têm catálogo;
  - notícias: ARTIGOS de scripts/build_noticias.py.

O arquivo sai sem carimbo de tempo de propósito: o validate.yml
regenera o índice e compara com o commitado, e um campo volátil
quebraria a conferência a cada rodada. Quem muda o índice é o
conteúdo (valor novo de uma série, notícia nova), nunca o relógio.

Rode depois de build_indicadores.py e antes do sync_nav.py, como
no validate.yml e no monitor.yml:

    python scripts/build_busca.py
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SAIDA = DOCS / "data" / "busca.json"

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_en  # noqa: E402
import build_indicadores as bi  # noqa: E402
import build_noticias as bn  # noqa: E402


# --------------------------------------------------------------------- séries
# Termos a mais, por slug, para as intenções que os campos "outros" das
# páginas não cobrem sozinhos. Curto de propósito: o grosso da busca
# vem do nome, do grupo e dos "outros" que cada série já declara.
CHAVES_SERIES = {
    "dolar": "cambio dolar americano moeda americana eua usd",
    "igp-m": "aluguel reajuste de aluguel contrato de aluguel",
    "salario-minimo": "piso nacional piso salarial trabalhador",
    "meta-selic": "taxa basica juros basicos copom banco central",
    "desemprego": "trabalho emprego desocupacao pnad continua",
    "divida-bruta": "divida publica governo federal tesouro",
}

# Sugestões da paleta vazia, na ordem em que aparecem (a mesma do
# protótipo aprovado): Selic, IPCA em 12 meses, Dólar, salário mínimo
# e o comparador de renda fixa (este entra nas calculadoras).
DESTAQUES_SERIES = ["meta-selic", "ipca-12-meses", "dolar", "salario-minimo"]
DESTAQUE_CALCULADORA = "comparador-renda-fixa/"


def _nome_serie(nome: str) -> str:
    """Nome do catálogo sem a unidade entre parênteses no fim."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", nome).strip()


def _valor_en(codigo: int, v: float) -> str:
    p = bi.PAGINAS[codigo]
    pref = "BRL " if p.get("pref") == "R$ " else p.get("pref", "")
    suf = build_en.UNIDADE_EN.get(p.get("suf", ""), p.get("suf", ""))
    return f"{pref}{build_en.fmt(v, p['casas'])}{suf}"


def _ref_en(codigo: int, dt) -> str:
    if bi.mensal(codigo):
        return f"{build_en.MESES_EN[dt.month - 1]} {dt.year}"
    return build_en.data_en(dt.strftime("%d/%m/%Y"))


def itens_series() -> list[dict]:
    destaques = {slug: i + 1 for i, slug in enumerate(DESTAQUES_SERIES)}
    itens = []
    for item in bi.series_config():
        codigo = item["codigo"]
        pagina = bi.PAGINAS[codigo]
        slug = pagina["slug"]
        pts = bi.load_history(codigo)
        if not pts:
            raise SystemExit(f"série {codigo} ({slug}) sem histórico em data/")
        ultimo = pts[-1]
        chaves = " ".join(pagina.get("outros") or [])
        if slug in CHAVES_SERIES:
            chaves = (chaves + " " + CHAVES_SERIES[slug]).strip()
        entrada = {
            "t": "serie",
            "n": _nome_serie(item["nome"]),
            "e": build_en.SERIES_EN[codigo]["name"],
            "u": f"indicadores/{slug}/",
            "x": bi.valor(codigo, ultimo["valor"]),
            "y": _valor_en(codigo, ultimo["valor"]),
            "r": bi.data_ref(codigo, ultimo["dt"]),
            "s": _ref_en(codigo, ultimo["dt"]),
            "g": item["grupo"],
            "k": chaves,
        }
        if slug in destaques:
            entrada["d"] = destaques[slug]
        itens.append(entrada)
    return itens


# --------------------------------------------------------------- calculadoras
# Resumo curto (o texto da direita na paleta) e termos de busca por
# calculadora do hub. O hub é a fonte dos nomes e endereços; se uma
# calculadora nova entrar no hub sem passar por aqui, o build quebra
# nomeando a que falta, como validar_fontes faz com as séries.
CALCULADORAS_EXTRA = {
    "comparador-renda-fixa/": (
        "CDB, LCI, LCA, Tesouro e poupança",
        "cdb lci lca tesouro direto renda fixa investimento rendimento imposto de renda"),
    "darf-em-atraso/": (
        "multa e juros de mora",
        "darf imposto de renda atraso multa juros carne leao guia vencida"),
    "emprestimos-e-financiamentos/": (
        "Price e SAC, com IOF e CET",
        "emprestimo financiamento price sac cet parcela credito veiculo imovel"),
    "preco-medio/": (
        "ações, com a apuração do imposto",
        "acoes bolsa b3 preco medio apuracao darf 6015 day trade ganho de capital"),
    "correcao/": (
        "IPCA, IGP-M, INPC e IGP-DI",
        "correcao monetaria atualizar valor indice de preco"),
    "reajuste/": (
        "aluguel e contratos pelo índice",
        "reajuste aluguel contrato indice aniversario clausula"),
    "correcao-monetaria-com-multa-e-juros/": (
        "dívida vencida, linha a linha",
        "divida vencida multa juros de mora correcao cobranca"),
    "simulador-cdi/": (
        "percentual do CDI, bruto e líquido",
        "cdi simulador rendimento cdb percentual do cdi"),
    "comparador/": (
        "acumulado mês a mês",
        "comparador selic cdi ipca acumulado periodo historico"),
    "poupanca-mes-a-mes/": (
        "rendimento mês a mês",
        "poupanca rendimento caderneta mes a mes regra antiga nova"),
    "ptax-por-data/": (
        "cotação do dólar de uma data",
        "ptax dolar data cotacao compra venda banco central"),
}


def _itens_do_hub() -> list[tuple[str, str, str]]:
    """A lista `itens` de pagina_hub() em build_calculadoras.py."""
    fonte = (ROOT / "scripts" / "build_calculadoras.py").read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    for no in ast.walk(arvore):
        if isinstance(no, ast.FunctionDef) and no.name == "pagina_hub":
            for stmt in ast.walk(no):
                if isinstance(stmt, ast.Assign) and any(
                        isinstance(a, ast.Name) and a.id == "itens" for a in stmt.targets):
                    return [tuple(x) for x in ast.literal_eval(stmt.value)]
    raise SystemExit("lista `itens` do hub não encontrada em build_calculadoras.py")


def itens_calculadoras() -> list[dict]:
    itens = []
    for url, nome, _txt in _itens_do_hub():
        chave = url.lstrip("/")
        if chave not in CALCULADORAS_EXTRA:
            raise SystemExit(
                f"calculadora {chave} está no hub mas falta em CALCULADORAS_EXTRA "
                f"(scripts/build_busca.py): defina o resumo e os termos de busca dela")
        resumo, chaves = CALCULADORAS_EXTRA[chave]
        entrada = {"t": "calculadora", "n": nome, "u": chave, "x": resumo, "k": chaves}
        if chave == DESTAQUE_CALCULADORA:
            entrada["d"] = len(DESTAQUES_SERIES) + 1
        itens.append(entrada)
    return itens


# --------------------------------------------------------------------- páginas
def _valor_indice_combustiveis() -> str:
    """A maior nota da edição mais recente do ICE-UF, para a paleta."""
    try:
        dados = json.loads((DOCS / "data" / "indices-uf.json").read_text(encoding="utf-8"))
        edicao = dados["edicoes"][-1]
        ufs = [r for r in edicao["resultados"] if r["uf"] != "BR"]
        maior = max(ufs, key=lambda r: r["nota"])
        nota = f"{maior['nota']:.1f}".replace(".", ",")
        return f"{maior['nome']} com {nota} (Brasil = 100)"
    except (KeyError, TypeError, ValueError, OSError, IndexError):
        return "quanto o combustível pesa em cada estado (Brasil = 100)"


def _valor_combustiveis() -> str:
    """Preço nacional da gasolina comum na semana mais recente da ANP."""
    try:
        dados = json.loads((DOCS / "data" / "combustiveis.json").read_text(encoding="utf-8"))
        semana = dados["semanas"][max(dados["semanas"])]
        medio = semana["brasil"]["gasolina-comum"]["medio"]
        return f"gasolina comum a R$ {medio:.2f}".replace(".", ",") + "/L no Brasil"
    except (KeyError, TypeError, ValueError, OSError):
        return "preços da ANP, por estado"


PAGINAS_FIXAS = [
    {"t": "pagina", "n": "Painel", "e": "Dashboard", "u": "index.html",
     "u2": "en/index.html", "x": "os indicadores de hoje",
     "k": "painel inicio capa home hoje resumo"},
    {"t": "pagina", "n": "Indicadores", "e": "Indicators", "u": "indicadores/",
     "u2": "en/indicadores/", "x": "todas as séries, por tema",
     "k": "indicadores series catalogo lista temas hub"},
    {"t": "pagina", "n": "Calculadoras", "e": "Calculators", "u": "calculadoras/",
     "u2": "calculadoras/", "x": "todas as ferramentas",
     "k": "calculadoras ferramentas simuladores hub"},
    {"t": "pagina", "n": "Juros por banco", "u": "taxas-de-juros/",
     "x": "cheque especial, rotativo, consignado…",
     "k": "juros bancos banco cheque especial rotativo consignado cartao de credito "
            "emprestimo pessoal financiamento taxas mediana instituicao"},
    {"t": "pagina", "n": "Combustíveis", "u": "combustiveis/",
     "x": _valor_combustiveis(),
     "k": "combustiveis gasolina etanol diesel gnv glp botijao posto anp precos combustivel"},
    {"t": "pagina", "n": "Índice de Combustíveis por Estado (ICE-UF)", "u": "combustiveis/indice/",
     "x": _valor_indice_combustiveis(),
     "k": "indice combustiveis estado uf ice-uf ranking gasolina botijao glp mais caro barato anp"},
    {"t": "pagina", "n": "Notícias", "u": "noticias/",
     "x": "análises com os dados do site",
     "k": "noticias materias analises explicadas jornal"},
    {"t": "pagina", "n": "Calendário econômico", "u": "calendario/",
     "x": "as divulgações da semana",
     "k": "calendario agenda divulgacoes semana eventos copom ipca pnad datas"},
    {"t": "pagina", "n": "Dados abertos", "e": "Open data", "u": "dados/",
     "u2": "en/dados/", "x": "datasets, API e citações",
     "k": "dados abertos dataset download csv json api publica kaggle hugging face "
            "zenodo figshare citacao doi licenca"},
    {"t": "pagina", "n": "Imprensa", "u": "imprensa/",
     "x": "mesa de dados para jornalistas",
     "k": "imprensa jornalistas midia press release mesa de dados pauta embargo"},
    {"t": "pagina", "n": "Links", "u": "links/",
     "x": "os links da bio: notícia, site, calculadoras e redes",
     "k": "links bio instagram flipboard linkedin kaggle redes sociais"},
    {"t": "pagina", "n": "Boletim Focus", "e": "Focus survey", "u": "focus/",
     "u2": "en/focus/", "x": "expectativas do mercado",
     "k": "focus boletim expectativas mercado projecoes banco central relatorio"},
    {"t": "pagina", "n": "Servidor MCP", "e": "MCP server", "u": "mcp/",
     "u2": "en/mcp/", "x": "os dados no seu assistente de IA",
     "k": "mcp servidor protocolo contexto modelo ia claude assistente conector"},
]


# -------------------------------------------------------------------- notícias
def itens_noticias() -> list[dict]:
    return [
        {"t": "noticia", "n": a["titulo"], "u": f"noticias/{a['slug']}/",
         "x": a["publicado"].strftime("%d/%m/%Y"), "k": ""}
        for a in bn.ARTIGOS
    ]


def gerar() -> dict:
    return {"v": 1, "itens": (itens_series() + itens_calculadoras()
                              + PAGINAS_FIXAS + itens_noticias())}


def main() -> None:
    dados = gerar()
    texto = json.dumps(dados, ensure_ascii=False, indent=1) + "\n"
    SAIDA.write_text(texto, encoding="utf-8")
    por_tipo = {}
    for item in dados["itens"]:
        por_tipo[item["t"]] = por_tipo.get(item["t"], 0) + 1
    print(f"índice da busca gerado: {len(dados['itens'])} itens "
          f"({', '.join(f'{k}: {v}' for k, v in sorted(por_tipo.items()))}) "
          f"em docs/data/busca.json ({len(texto.encode('utf-8'))} bytes).")


if __name__ == "__main__":
    main()
