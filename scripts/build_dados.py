#!/usr/bin/env python3
"""
build_dados.py — Séries em CSV (Excel brasileiro) e a página /dados/.

Para cada série de config.yml, escreve docs/data/<codigo>_history.csv a partir
de data/<codigo>_history.json, no formato que o Excel em português abre sem
assistente de importação: separador ponto e vírgula, vírgula decimal, datas
dd/mm/aaaa e BOM UTF-8 para os acentos. O JSON continua sendo o formato de
máquina; o CSV é para quem trabalha com planilha.

E gera docs/dados/index.html, a página de download com cada série, produtor,
licença, último dado e os links de CSV e JSON. Sem data/hora da coleta no
conteúdo: a página só muda quando algum dado muda.

    python scripts/build_dados.py
"""

from __future__ import annotations

import csv
import datetime
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_pages import jsonld_script, migalhas  # noqa: E402
from servidor_mcp import catalogo as cat  # noqa: E402

DATA_DIR = ROOT / "data"
DOCS_DATA = ROOT / "docs" / "data"
OUT_DIR = ROOT / "docs" / "dados"
BASE_URL = bi.BASE_URL
DADOS_URL = f"{BASE_URL}/dados/"
KAGGLE_URL = "https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas"
HUGGINGFACE_URL = "https://huggingface.co/datasets/iosbilario/observatorio-de-taxas"
NOTEBOOK_URL = "https://www.kaggle.com/code/iosbilario/brazilian-indicators-explorando-o-dataset"
WRITEUP_URL = "https://www.kaggle.com/writeups/iosbilario/observatrio-de-taxas-an-open-dataset-of-brazilia"
ZENODO_DATASET_URL = "https://zenodo.org/records/25758474"
DOI_DATASET_ZENODO_URL = "https://doi.org/10.5281/zenodo.25758473"
FIGSHARE_DATASET_URL = "https://doi.org/10.6084/m9.figshare.35510752"
FIGSHARE_NOTEBOOKS_URL = "https://doi.org/10.6084/m9.figshare.35510770"
FIGSHARE_COLECAO_URL = "https://doi.org/10.6084/m9.figshare.c.8945494"
LICENCA_DADOS_URL = "https://github.com/iosbilario/observatorio-taxas/blob/main/LICENSE-DADOS.md"
DOI_CONCEITO_URL = "https://doi.org/10.5281/zenodo.24151062"


def csv_da_serie(codigo: int) -> str:
    """CSV da série inteira: data;valor, vírgula decimal, BOM para o Excel."""
    pts = json.loads((DATA_DIR / f"{codigo}_history.json").read_text(encoding="utf-8"))
    pts.sort(key=lambda p: bi.parse_date(p["data"]))
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["data", "valor"])
    for p in pts:
        w.writerow([p["data"], str(p["valor"]).replace(".", ",")])
    return "﻿" + buf.getvalue()


def licenca_txt(codigo: int) -> str:
    prod = cat.SERIES[codigo]["produtor"]
    if prod is cat.BCB:
        return "ODbL 1.0, com atribuição ao Banco Central do Brasil"
    return f"termos do produtor ({prod['sigla']}); o Observatório não relicencia a série"


def bloco_juros() -> tuple[str, dict | None]:
    """A seção de taxas de juros por banco na página de dados abertos.

    Lê o retrato data/taxas_juros.json (coletado por fetch_juros.py do
    serviço Olinda taxaJuros v2 do Banco Central, licença ODbL) e devolve o
    bloco HTML da página e a entrada de Dataset do catálogo JSON-LD. Sem
    retrato, devolve vazio: a página segue só com as séries.
    """
    caminho = DATA_DIR / "taxas_juros.json"
    if not caminho.exists():
        return "", None
    retrato = json.loads(caminho.read_text(encoding="utf-8"))
    n_mod = len(retrato["modalidades"])
    n_linhas = sum(len(m["instituicoes"]) for m in retrato["modalidades"])
    dataset = {
        "@type": "Dataset",
        "name": "Taxas de juros de operações de crédito por instituição financeira",
        "description": ("Taxa média de juros por modalidade de crédito e por instituição "
                        "financeira, nas janelas de apuração do Banco Central do Brasil "
                        "(cinco dias úteis; médias mensais no financiamento imobiliário), "
                        "coletada do serviço Olinda taxaJuros v2 e republicada pelo "
                        "Observatório de Taxas."),
        "url": f"{BASE_URL}/taxas-de-juros/",
        "license": "https://opendatacommons.org/licenses/odbl/1-0/",
        "creator": {"@type": "Organization", "name": "Banco Central do Brasil",
                    "url": "https://www.bcb.gov.br/"},
        "provider": {"@type": "Organization", "name": "Banco Central do Brasil",
                     "url": "https://www.bcb.gov.br/"},
        "spatialCoverage": {"@type": "Place", "name": "Brasil"},
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": f"{BASE_URL}/data/taxas-juros.json"},
            {"@type": "DataDownload", "encodingFormat": "text/csv",
             "contentUrl": f"{BASE_URL}/data/taxas-juros.csv"}]}
    html_bloco = f"""
<section class="card" aria-labelledby="juros-t"><h2 id="juros-t">Taxas de juros de crédito por instituição</h2>
<p>As {n_mod} modalidades de crédito com a taxa média de cada instituição financeira na janela mais
recente publicada pelo Banco Central ({n_linhas} linhas), do conjunto servido pelo serviço Olinda
taxaJuros v2, sob licença ODbL. A leitura das tabelas fica em
<a href="{BASE_URL}/taxas-de-juros/">taxas de juros por banco</a>.</p>
<p><a class="alvo" href="{BASE_URL}/data/taxas-juros.csv" download>CSV</a> ·
<a class="alvo" href="{BASE_URL}/data/taxas-juros.json">JSON</a></p></section>"""
    return html_bloco, dataset


def bloco_combustiveis() -> tuple[str, dict | None]:
    """Bloco e Dataset dos preços de combustíveis da ANP (LPC).

    Segunda fonte fora do SGS e fora do próprio Banco Central: a entrada
    fica separada das séries e dos juros, com a ANP como produtora e a
    licença aberta do Decreto nº 8.777/2016 como termos (a agência não
    nomeia licença fechada para a série; o decreto declara a livre
    utilização dos dados abertos federais, creditada a fonte). Sem o
    retrato da coleta (ambiente sem data/combustiveis.json), o bloco some
    e a página segue só com as séries e os juros.
    """
    caminho = ROOT / "data" / "combustiveis.json"
    if not caminho.exists():
        return "", None
    retrato = json.loads(caminho.read_text(encoding="utf-8"))
    semana = retrato["semanas"][max(retrato["semanas"])]
    ini = datetime.date.fromisoformat(semana["inicio"])
    fim = datetime.date.fromisoformat(semana["fim"])
    coleta = datetime.date.fromisoformat(retrato["coletado_em"])
    meses = [p["mes"] for p in retrato["mensal"]["brasil"]["gasolina-comum"]]
    dataset = {
        "@type": "Dataset",
        "name": "Preços médios de combustíveis e de GLP no Brasil e por estado (ANP, LPC)",
        "description": ("Preços médios semanais de revenda de gasolina comum, etanol hidratado, "
                        "óleo diesel, GNV e GLP P13 (botijão) no Brasil e médias mensais desde 2001, "
                        "do Levantamento de Preços de Combustíveis da ANP, publicados como dados "
                        "abertos sob o Decreto nº 8.777/2016, que declara a livre utilização dos "
                        "dados abertos do Executivo federal creditada a fonte."),
        "url": f"{BASE_URL}/combustiveis/",
        "license": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm",
        "creator": {"@type": "Organization",
                    "name": "Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP)",
                    "url": "https://www.gov.br/anp/"},
        "provider": {"@type": "Organization",
                     "name": "Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP)",
                     "url": "https://www.gov.br/anp/"},
        "spatialCoverage": {"@type": "Place", "name": "Brasil"},
        "temporalCoverage": f"{meses[0]}/..",
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "text/csv",
             "contentUrl": f"{BASE_URL}/data/combustiveis.csv"},
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": f"{BASE_URL}/data/combustiveis.json"}],
    }
    html_bloco = f"""
<section class="card" aria-labelledby="comb-t"><h2 id="comb-t">Preços de combustíveis (ANP)</h2>
<p>Os preços médios de revenda de gasolina comum, etanol hidratado, óleo diesel, GNV e botijão de gás
(GLP P13) do <strong>Levantamento de Preços de Combustíveis da ANP</strong>: as semanas recentes coletadas
(a mais nova é a de {ini.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')}, coletada em
{coleta.strftime('%d/%m/%Y')}) e as médias mensais do Brasil desde 2001, com a média oficial da ANP, sem
recálculo. Os dados abertos da seção ficam separados dos arquivos do SGS, e a página da seção é
<a class="alvo" href="{BASE_URL}/combustiveis/">Preços de combustíveis</a>.</p>
<p><a class="alvo" href="{BASE_URL}/data/combustiveis.csv" download>CSV</a> ·
<a class="alvo" href="{BASE_URL}/data/combustiveis.json">JSON</a></p></section>"""
    return html_bloco, dataset


def bloco_dataset(n_series: int) -> str:
    """A seção do dataset das séries: o mesmo acervo desta página republicado
    todo mês como dataset aberto no Kaggle e no Hugging Face, com o notebook
    público que explora o pacote e o artigo (Writeup) que o apresenta. A
    rodada de dezembro de 2026 foi também arquivada no Zenodo e no Figshare,
    depósitos manuais daquela rodada, cada um com DOI próprio. O depósito no
    Mendeley Data segue em moderação e sem DOI ativo, por isso não entra
    aqui até ser aprovado.

    Os números do pacote (105 arquivos de dados, cerca de 3,7 MB) são os da
    rodada de dezembro de 2026: conferem com a página pública do dataset e
    com a saída do exportador (scripts/export_datasets.py, que monta 49
    séries, 98 arquivos de histórico e os arquivos de juros, combustíveis,
    catálogo, licença e cartão). A republicação é mensal (workflow
    datasets-mensal.yml, dia 5) e a contagem anda com o acervo, por isso o
    texto amarra o retrato à rodada em vez de prometer um número fixo.
    """
    return f"""
<section class="card" aria-labelledby="dataset-t"><h2 id="dataset-t">Dataset das séries</h2>
<p>O acervo completo desta página, as {n_series} séries do Banco Central, as taxas de juros de crédito
por instituição e os preços de combustíveis da ANP, é republicado todo mês como um dataset aberto
único, com o histórico de cada série em JSON e em CSV, o catálogo das séries e os termos de uso de
cada fonte. A republicação é automática, pelo pipeline do próprio repositório, e sai no dia 5 de
cada mês. Na rodada de dezembro de 2026, o pacote somava 105 arquivos de dados e cerca de 3,7 MB.</p>
<p><a class="alvo" href="{KAGGLE_URL}">Dataset no Kaggle</a>: a página do dataset na plataforma, com
a descrição de cada arquivo e dos campos das tabelas.</p>
<p><a class="alvo" href="{HUGGINGFACE_URL}">Dataset no Hugging Face</a>: o mesmo pacote, com o
cartão do dataset e os arquivos para baixar ou ler por programa.</p>
<p><a class="alvo" href="{NOTEBOOK_URL}">Notebook público no Kaggle</a>: um caderno em Python que
abre o dataset e explora a Selic, o IPCA, a PTAX e os preços de combustíveis, pronto para rodar e
adaptar.</p>
<p><a class="alvo" href="{WRITEUP_URL}">Artigo no Kaggle</a>: um texto que apresenta o dataset e o
lê por meio de dez notebooks, cada um respondendo a uma pergunta só com o pacote, do que R$ 100 de
janeiro de 2015 compram hoje às taxas medianas do cheque especial e do rotativo do cartão de
crédito entre as instituições.</p>
<p><a class="alvo" href="{ZENODO_DATASET_URL}">Dataset no Zenodo</a>: o mesmo pacote arquivado
sob o DOI de conceito <a href="{DOI_DATASET_ZENODO_URL}">10.5281/zenodo.25758473</a>, que resolve
sempre para a versão mensal mais recente do dataset.</p>
<p><a class="alvo" href="{FIGSHARE_DATASET_URL}">Dataset no Figshare</a>: o mesmo pacote sob
CC BY 4.0, com os <a href="{FIGSHARE_NOTEBOOKS_URL}">notebooks de análise</a> como item
companheiro e os dois reunidos numa <a href="{FIGSHARE_COLECAO_URL}">coleção</a>, cada registro
com seu DOI.</p>
<p>As licenças são as de cada produtor, como no restante desta página: as séries do SGS e as taxas de
juros seguem a ODbL 1.0 do Banco Central do Brasil, com atribuição, e os preços de combustíveis são
de uso livre com atribuição à ANP, nos termos do Decreto nº 8.777/2016. Os termos completos de cada
conjunto estão em <a href="{LICENCA_DADOS_URL}">LICENSE-DADOS.md</a>. Para citar o projeto, o
repositório traz o CITATION.cff (o botão Cite this repository do GitHub) e o DOI de conceito
<a href="{DOI_CONCEITO_URL}">10.5281/zenodo.24151062</a>, que resolve sempre para a versão mais
recente, junto da atribuição a cada produtor.</p></section>"""


def pagina(linhas: list[dict], juros_html: str = "", juros_dataset: dict | None = None,
           comb_html: str = "", comb_dataset: dict | None = None,
           dataset_html: str = "") -> str:
    title = "Dados abertos em CSV e JSON | Observatório de Taxas"
    desc = (f"Baixe as {len(linhas)} séries do Observatório de Taxas em CSV pronto para o Excel e em JSON, "
            "com produtor, licença e último dado de cada uma. Séries oficiais do Banco Central, "
            "conferidas em tentativas de hora em hora e versionadas em aberto, as taxas de juros "
            "de crédito por instituição, do serviço Olinda do mesmo Banco Central, e os preços de "
            "combustíveis do Levantamento de Preços de Combustíveis da ANP. O acervo completo "
            "também é republicado todo mês como dataset aberto no Kaggle e no Hugging Face, com "
            "um notebook público em Python, e arquivado no Zenodo e no Figshare.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Dados abertos", DADOS_URL)])
    catalogo = {
        "@context": "https://schema.org", "@type": "DataCatalog", "@id": f"{DADOS_URL}#catalogo",
        "name": "Observatório de Taxas — dados abertos em CSV e JSON", "url": DADOS_URL, "inLanguage": "pt-BR",
        "publisher": {"@type": "Organization", "name": "Observatório de Taxas", "url": f"{BASE_URL}/"},
        "dataset": [{"@type": "Dataset", "name": f"{l['nome']} (SGS {l['codigo']})",
                     "description": (f"Série histórica de {l['nome']} ({l['unidade']}), produzida por "
                                     f"{l['produtor_nome']} e distribuída na série {l['codigo']} do SGS do "
                                     f"Banco Central, desde {l['desde']}. Coletada e versionada pelo "
                                     "Observatório de Taxas, em CSV e JSON abertos."),
                     "url": l["pagina"], "license": bi.licenca_url(l["codigo"]),
                     "creator": {"@type": "Organization", "name": l["produtor_nome"],
                                 "url": l["produtor_url"]},
                     "provider": {"@type": "Organization", "name": "Banco Central do Brasil",
                                  "url": "https://www.bcb.gov.br/"},
                     "spatialCoverage": {"@type": "Place", "name": "Brasil"},
                     "temporalCoverage": f"{l['desde_iso']}/..",
                     "distribution": [
                         {"@type": "DataDownload", "encodingFormat": "text/csv",
                          "contentUrl": f"{BASE_URL}/data/{l['codigo']}_history.csv"},
                         {"@type": "DataDownload", "encodingFormat": "application/json",
                          "contentUrl": f"{BASE_URL}/data/{l['codigo']}_history.json"}]}
                    for l in linhas]
                   + ([juros_dataset] if juros_dataset else [])
                   + ([comb_dataset] if comb_dataset else []),
    }
    jsonld = (jsonld_script(catalogo) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    blocos, grupo_atual = [], None
    for l in linhas:
        if l["grupo"] != grupo_atual:
            if grupo_atual is not None:
                blocos.append("</tbody></table></div>")
            grupo_atual = l["grupo"]
            gid = "g-" + "".join(c if c.isalnum() else "-" for c in grupo_atual.lower())
            blocos.append(f'<h2 class="grupo" id="{gid}">{bi.e(grupo_atual)}</h2>'
                          f'<div class="rolagem"><table class="tabela-hub"><caption>Séries de {bi.e(grupo_atual)}: último dado, produtor, licença e download</caption><thead><tr><th scope="col">Série</th>'
                          '<th scope="col">Último dado</th><th scope="col">Produtor e licença</th>'
                          '<th scope="col">Baixar</th></tr></thead><tbody>')
        blocos.append(
            f'<tr><td><a href="{l["pagina"]}">{bi.e(l["nome"])}</a><br>'
            f'<span class="mut">SGS {l["codigo"]} · {bi.e(l["unidade"])} · desde {l["desde"]}</span></td>'
            f'<td class="num">{bi.e(l["valor"])}<br><span class="mut">{bi.e(l["ref"])}</span></td>'
            f'<td>{bi.e(l["produtor_nome"])}<br><span class="mut">{bi.e(licenca_txt(l["codigo"]))} '
            f'(<a class="alvo" href="{bi.licenca_url(l["codigo"])}" aria-label="Termos de uso da série {bi.e(l["nome"])}">termos</a>)</span></td>'
            f'<td><a class="alvo" href="{BASE_URL}/data/{l["codigo"]}_history.csv" download aria-label="CSV da série {bi.e(l["nome"])}">CSV</a> · '
            f'<a class="alvo" href="{BASE_URL}/data/{l["codigo"]}_history.json" aria-label="JSON da série {bi.e(l["nome"])}">JSON</a></td></tr>')
    blocos.append("</tbody></table></div>")
    corpo = f"""<article>
<h1>Dados abertos em CSV e JSON</h1>
<p class="lead">As {len(linhas)} séries acompanhadas pelo Observatório de Taxas, prontas para baixar: CSV no formato
que o Excel em português abre direto e JSON para programas. Cada linha diz quem produz o número e sob qual licença
ele pode ser reutilizado.</p>
<p class="mut">O CSV usa separador ponto e vírgula, vírgula decimal e datas em dd/mm/aaaa, com uma observação por
linha e o histórico completo da série. Os valores são os publicados no SGS do Banco Central do Brasil, conferidos em tentativas
de hora em hora sem alteração, e cada mudança vira um commit no
<a href="https://github.com/iosbilario/observatorio-taxas">repositório público</a>, então dá para conferir o que
mudou e quando. A lista em formato de máquina está em <a href="{BASE_URL}/data/series.json">series.json</a>, e
assistentes de IA podem consultar as séries do Banco Central pelo <a href="{BASE_URL}/mcp/">servidor MCP</a>.
Quem integra por programa tem a descrição formal de cada arquivo na
<a href="{BASE_URL}/openapi.json">especificação OpenAPI</a>, que dá para navegar e testar na
<a href="{BASE_URL}/api/">página da API</a>.</p>
{"".join(blocos)}{juros_html}{comb_html}{dataset_html}
<section class="card" aria-labelledby="citar-t"><h2 id="citar-t">Como citar</h2>
<p>Para as séries do Banco Central, a licença ODbL pede atribuição. Um formato que resolve: fonte, Banco Central
do Brasil (SGS, série correspondente); dados via Observatório de Taxas ({DADOS_URL}). Para os preços de
combustíveis, a fonte é a Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de
Preços de Combustíveis, dados abertos sob o Decreto nº 8.777/2016; dados via Observatório de Taxas ({DADOS_URL}).
Para as séries de outros produtores, cite o produtor indicado em cada linha e confira os termos dele antes de
redistribuir.</p></section>
</article>"""
    return bi.head(title, desc, DADOS_URL, jsonld, crumb_html) + corpo + bi.rodape(
        "IPCA, IPCA-15, INPC e desocupação produzidos pelo IBGE; IGP-M e IGP-DI pela FGV IBRE; CDI pela B3; "
        "estoque de empregos formais pelo MTE (Novo CAGED); as demais séries pelo Banco Central do Brasil; "
        "preços de combustíveis pela ANP (Levantamento de Preços de Combustíveis)")


def main() -> None:
    DOCS_DATA.mkdir(parents=True, exist_ok=True)
    linhas = []
    for item in bi.series_config():
        cod = item["codigo"]
        pts = bi.load_history(cod)
        if not pts:
            print(f"[aviso] série {cod} sem histórico; CSV não gerado.")
            continue
        (DOCS_DATA / f"{cod}_history.csv").write_text(csv_da_serie(cod), encoding="utf-8", newline="")
        fechados, _ = bi.completos(cod, pts)
        ult = fechados[-1]
        linhas.append({"codigo": cod, "nome": cat.SERIES[cod]["nome"], "grupo": item.get("grupo", "Outros"),
                       "unidade": cat.SERIES[cod]["unidade"], "pagina": bi.url_pagina(cod),
                       "produtor_nome": cat.SERIES[cod]["produtor"]["nome"],
                       "produtor_url": cat.SERIES[cod]["produtor"]["url"],
                       "desde_iso": pts[0]["dt"].strftime("%Y-%m-%d"),
                       "valor": bi.valor(cod, ult["valor"]), "ref": bi.data_ref(cod, ult["dt"]),
                       "desde": pts[0]["dt"].strftime("%d/%m/%Y")})
    juros_html, juros_dataset = bloco_juros()
    comb_html, comb_dataset = bloco_combustiveis()
    dataset_html = bloco_dataset(len(linhas))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "index.html").write_text(
        pagina(linhas, juros_html, juros_dataset, comb_html, comb_dataset, dataset_html),
        encoding="utf-8")
    print(f"Gerados {len(linhas)} CSV em docs/data/ + página em docs/dados/.")


if __name__ == "__main__":
    main()
