#!/usr/bin/env python3
# ===========================================================================
# export_datasets.py — Monta o pacote de dataset do Observatório de Taxas
# para o Kaggle e o Hugging Face, a partir dos dados públicos já gerados
# em docs/data/. Nenhum dado novo é criado: é o mesmo conteúdo do site,
# empacotado com os metadados que cada plataforma pede.
#
# Saída (padrão: build/dataset/, fora do versionamento):
#   series.json              catálogo das séries (código SGS, nome, grupo,
#                            valor atual, data de referência)
#   historicos-<codigo>_history.json e .csv
#                            histórico completo de cada série do catálogo,
#                            na raiz do pacote (ver a nota abaixo)
#   taxas-juros.json/.csv    juros de crédito por instituição (BCB, Olinda)
#   combustiveis.json/.csv   preços de combustíveis (ANP, LPC)
#   LICENSE-DADOS.md         cópia dos termos de uso dos dados do repo
#   README.md                cartão do dataset: front matter YAML no
#                            formato do Hugging Face + texto completo
#   dataset-metadata.json    metadados no formato do Kaggle, com
#                            "isPrivate": false (dataset público),
#                            subtítulo, descrição e a lista de recursos
#                            com a descrição de cada arquivo e os
#                            descritores de colunas dos tabulares
#                            (campo "resources"; quem o aplica no
#                            Kaggle é a atualização de metadados que
#                            o publicar_datasets.py roda depois da
#                            subida, não a criação nem a nova versão)
#
# Por que os históricos ficam na raiz, e não numa subpasta: a CLI do
# Kaggle ignora subdiretórios no envio por padrão (--dir-mode skip).
# Na primeira publicação real (28/12/2026) só os 7 arquivos da raiz
# subiram e os 98 históricos ficaram de fora, sem erro no log. Com os
# nomes achatados (historicos-<codigo>_history.*), o mesmo pacote vale
# para o Kaggle e para o Hugging Face, sem depender de --dir-mode.
#
# O usuário do Kaggle entra no "id" do dataset-metadata.json pela variável
# de ambiente KAGGLE_USERNAME (ou --kaggle-user). Sem ele, o script grava
# um marcador e avisa: a publicação de verdade (publicar_datasets.py)
# regrava o id a partir do secret antes de chamar a CLI do Kaggle.
#
# Uso:
#   python scripts/export_datasets.py [--dados docs/data] \
#       [--saida build/dataset] [--kaggle-user USUARIO]
# ===========================================================================
import argparse
import json
import os
import shutil
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SLUG = "observatorio-de-taxas"
TITULO_KAGGLE = "Brazilian Indicators — Observatório de Taxas"

# A CLI do Kaggle (2.2.6) valida o subtítulo entre 20 e 80 caracteres,
# na criação e em cada nova versão; fora disso a publicação falha.
SUBTITULO_KAGGLE = (
    "Brazilian economic indicators from official sources, updated monthly.")

# Descrição do dataset no Kaggle: versão enxuta do README do pacote,
# sem o front matter do Hugging Face e em inglês, que é o idioma do
# título e da página na plataforma. A CLI manda a descrição na criação
# e em cada nova versão, então o texto persiste sem edição manual.
DESCRICAO_KAGGLE = """Brazilian economic indicators and prices from official sources, collected and republished by [Observatório de Taxas](https://observatoriodetaxas.tec.br), a free public website. No figure is produced by the Observatório: it collects from the official sources, records the collection date and republishes with attribution.

## Contents

- `series.json`: catalog of the {n_series} series in the package (SGS code, name, group, latest value, number of points and reference date).
- `historicos-<codigo>_history.json` and `.csv`: full history of each series, one file per series at the package root. JSON points carry `data` (dd/mm/yyyy) and `valor`; the CSV uses `;` as separator and a decimal comma, as published on the site.
- `taxas-juros.json` and `.csv`: credit interest rates by financial institution and modality, from the Central Bank of Brazil's Olinda taxaJuros v2 service.
- `combustiveis.json` and `.csv`: weekly average fuel resale prices (gasoline, ethanol, diesel, CNG and LPG), national and by state, from ANP's Fuel Price Survey (LPC), with monthly history.
- `LICENSE-DADOS.md`: full terms of use for each dataset (in Portuguese).

Series include the Selic target and the annualized Selic rate, IPCA and its breakdowns, PTAX (dollar and euro), GDP and IBC-Br, public debt, credit, the minimum wage and the unemployment rate.

## Sources and licenses

There is no single license for this package; each dataset follows the terms of its producer (details in `LICENSE-DADOS.md`):

- Central Bank of Brazil series (SGS) and bank credit rates (Olinda service): Open Database License (ODbL) 1.0, with attribution to the Banco Central do Brasil.
- ANP fuel prices: free use with attribution to ANP (Levantamento de Preços de Combustíveis), under ANP's Open Data Plan 2026-2028 and Decree 8.777/2016.
- Series produced by others and redistributed via SGS (IBGE, FGV IBRE, B3, MTE, among others) are not relicensed by the Observatório; cite the producer and the SGS channel.

## Updates

The site collects the series throughout the day and fuel prices every week. This package is republished monthly from the site's latest public data. For today's data, use the website or the data files described in the OpenAPI specification: https://observatoriodetaxas.tec.br/openapi.json

## How to cite

> Source: Observatório de Taxas (observatoriodetaxas.tec.br), with data from the Central Bank of Brazil (SGS and Olinda service) and ANP (Fuel Price Survey).
"""

# Descritores de colunas dos arquivos tabulares, no formato que a CLI
# do Kaggle aceita em resources[].schema.fields: "name" (obrigatório),
# "description" e "type" (string, numeric, boolean ou datetime; a CLI
# converte sinônimos como number e year). As descrições vão em inglês,
# como o resto da página do dataset na plataforma.
COLUNAS_HISTORICO = [
    {"name": "data", "type": "string",
     "description": "Reference date of the observation (dd/mm/yyyy)."},
    {"name": "valor", "type": "numeric",
     "description": "Value of the series on the date, as published by "
                    "the source (decimal comma in the CSV file)."},
]

COLUNAS_SERIES = [
    {"name": "codigo", "type": "numeric",
     "description": "SGS code of the series, in the Central Bank of "
                    "Brazil time series system."},
    {"name": "data_referencia", "type": "string",
     "description": "Reference date of the latest value (dd/mm/yyyy)."},
    {"name": "grupo", "type": "string",
     "description": "Thematic group of the series on the site (for "
                    "example Juros, Inflação, Câmbio or Atividade)."},
    {"name": "nome", "type": "string",
     "description": "Series name, in Portuguese."},
    {"name": "pontos", "type": "numeric",
     "description": "Number of points in the full history file of "
                    "the series."},
    {"name": "ultima_mudanca", "type": "string",
     "description": "Date when the value last changed (dd/mm/yyyy)."},
    {"name": "ultima_mudanca_em", "type": "string",
     "description": "Timestamp (ISO 8601, America/Sao_Paulo) of the "
                    "collection that observed the last change; null "
                    "until a change is observed by the collector."},
    {"name": "valor_atual", "type": "string",
     "description": "Latest value of the series, as a string in the "
                    "format published by the source."},
]

COLUNAS_JUROS = [
    {"name": "modalidade", "type": "string",
     "description": "Credit modality (for example revolving credit "
                    "card, payroll-deducted loans or vehicle financing)."},
    {"name": "segmento", "type": "string",
     "description": "Borrower segment: Pessoa Física (individuals) or "
                    "Pessoa Jurídica (companies)."},
    {"name": "tipo", "type": "string",
     "description": "Window type of the survey reported by the "
                    "Central Bank: diaria (daily) or mensal (monthly)."},
    {"name": "janela", "type": "string",
     "description": "Reference window of the rates (dd/mm/yyyy to "
                    "dd/mm/yyyy)."},
    {"name": "instituicao", "type": "string",
     "description": "Name of the financial institution."},
    {"name": "cnpj8", "type": "string",
     "description": "First eight digits of the institution's CNPJ "
                    "(Brazilian company registration number)."},
    {"name": "posicao", "type": "numeric",
     "description": "Position of the institution in the source's "
                    "ranking for the modality and window."},
    {"name": "taxa_ao_mes", "type": "numeric",
     "description": "Interest rate charged, in % per month (decimal "
                    "comma in the CSV file)."},
    {"name": "taxa_ao_ano", "type": "numeric",
     "description": "Interest rate charged, in % per year (decimal "
                    "comma in the CSV file)."},
]

COLUNAS_COMBUSTIVEIS = [
    {"name": "granularidade", "type": "string",
     "description": "Granularity of the row: semanal (weekly survey) "
                    "or mensal (monthly history)."},
    {"name": "abrangencia", "type": "string",
     "description": "Coverage of the row: Brasil (national average) "
                    "or the name of a state."},
    {"name": "produto", "type": "string",
     "description": "Fuel product: Gasolina comum, Etanol hidratado, "
                    "Óleo diesel, GNV or Botijão de gás (GLP P13)."},
    {"name": "referencia", "type": "string",
     "description": "Reference period of the row (survey week or "
                    "month)."},
    {"name": "unidade", "type": "string",
     "description": "Unit of the prices: R$/l, R$/m³ or R$ per 13 kg "
                    "LPG cylinder."},
    {"name": "preco_medio", "type": "numeric",
     "description": "Average resale price (decimal comma in the CSV "
                    "file)."},
    {"name": "preco_minimo", "type": "numeric",
     "description": "Lowest resale price found (decimal comma in the "
                    "CSV file)."},
    {"name": "preco_maximo", "type": "numeric",
     "description": "Highest resale price found (decimal comma in the "
                    "CSV file)."},
    {"name": "postos_pesquisados", "type": "numeric",
     "description": "Number of fuel stations surveyed in the period "
                    "and coverage."},
]


def recursos_kaggle(catalogo):
    """Monta o campo "resources" do dataset-metadata.json.

    É a lista de arquivos do pacote com a descrição de cada um (a
    "informação de arquivos" da página do dataset) e, nos tabulares,
    o esquema de colunas. A CLI do Kaggle confere que todo caminho
    listado existe no pacote e liga a descrição e as colunas ao
    arquivo de mesmo nome no envio, na criação e em cada nova versão.
    Os JSON com estrutura aninhada (taxas-juros.json e
    combustiveis.json) entram só com a descrição: não há uma lista
    plana de colunas para descrever.
    """
    recursos = [
        {"path": "series.json",
         "description": "Catalog of the series in the package: SGS "
                        "code, name, group, latest value, number of "
                        "points and reference date of each series.",
         "schema": {"fields": COLUNAS_SERIES}},
        {"path": "taxas-juros.json",
         "description": "Credit interest rates by financial "
                        "institution and modality, from the Central "
                        "Bank of Brazil's Olinda taxaJuros v2 service "
                        "(JSON document with source metadata and the "
                        "modalities list).",
         },
        {"path": "taxas-juros.csv",
         "description": "Credit interest rates by financial "
                        "institution and modality, one row per "
                        "institution, modality and survey window; "
                        "separator `;` and decimal comma.",
         "schema": {"fields": COLUNAS_JUROS}},
        {"path": "combustiveis.json",
         "description": "Weekly average fuel resale prices, national "
                        "and by state, from ANP's Fuel Price Survey "
                        "(LPC), with monthly history (JSON document "
                        "with source metadata and the price rows).",
         },
        {"path": "combustiveis.csv",
         "description": "Weekly average fuel resale prices, national "
                        "and by state, from ANP's Fuel Price Survey "
                        "(LPC), with monthly history; separator `;` "
                        "and decimal comma.",
         "schema": {"fields": COLUNAS_COMBUSTIVEIS}},
        {"path": "LICENSE-DADOS.md",
         "description": "Terms of use of each dataset in the package "
                        "(in Portuguese), as published in the "
                        "repository.",
         },
        {"path": "README.md",
         "description": "Dataset card: contents, sources, licenses, "
                        "update cadence and how to cite the package.",
         },
    ]
    for item in catalogo:
        codigo = item["codigo"]
        nome = item["nome"]
        for sufixo, formato in (("_history.json", "JSON"),
                                ("_history.csv", "CSV")):
            recursos.append({
                "path": f"historicos-{codigo}{sufixo}",
                "description": f"Full history of series {codigo} "
                               f"({nome}) in {formato}: one point per "
                               "date, with data (dd/mm/yyyy) and valor.",
                "schema": {"fields": COLUNAS_HISTORICO},
            })
    return recursos

README_MODELO = """---
license: other
license_name: termos-de-cada-fonte
license_link: https://github.com/iosbilario/observatorio-taxas/blob/main/LICENSE-DADOS.md
language:
  - pt
  - en
pretty_name: "Observatório de Taxas: indicadores econômicos brasileiros de fontes oficiais"
tags:
  - economia
  - financas
  - dados-abertos
  - brasil
  - banco-central
  - inflacao
  - juros
  - series-temporais
---

# Observatório de Taxas: indicadores econômicos brasileiros de fontes oficiais

Pacote de dados do [Observatório de Taxas](https://observatoriodetaxas.tec.br),
site público e gratuito que coleta, organiza e republica indicadores e
preços de fontes oficiais brasileiras. Este pacote é o mesmo conteúdo
público do site, reunido para uso direto em análise de dados. Nenhum número
é produzido pelo Observatório: ele coleta das fontes oficiais, registra a
data de cada coleta e republica com atribuição.

Pacote gerado em {gerado_em}, a partir dos dados públicos do site
(dados conferidos em {conferido_em}).

## Conteúdo

| Arquivo | O que é |
| --- | --- |
| `series.json` | Catálogo das {n_series} séries: código SGS, nome, grupo, valor atual, número de pontos e data de referência de cada uma |
| `historicos-<codigo>_history.json` | Histórico completo de cada série, em JSON: lista de pontos com `data` (dd/mm/aaaa) e `valor`. Um arquivo por série, na raiz do pacote |
| `historicos-<codigo>_history.csv` | O mesmo histórico em CSV, com separador `;` e decimal com vírgula, como o site publica |
| `taxas-juros.json` e `taxas-juros.csv` | Taxas de juros de operações de crédito por instituição financeira (modalidades para pessoa física e jurídica), do serviço Olinda taxaJuros v2 do Banco Central |
| `combustiveis.json` e `combustiveis.csv` | Preços médios semanais de revenda de combustíveis (gasolina, etanol, diesel, GNV e GLP), nacional e por estado, do Levantamento de Preços de Combustíveis da ANP, com histórico mensal |
| `LICENSE-DADOS.md` | Termos de uso completos de cada conjunto, como estão no repositório |

Entre as séries estão a meta Selic e a Selic anualizada, o IPCA e suas
aberturas, a PTAX (dólar e euro), o PIB e o IBC-Br, a dívida pública, o
crédito, o salário mínimo e a taxa de desocupação.

## Fontes e licenças

Não existe uma licença única para este pacote: cada conjunto segue os
termos de quem o produz e de quem o publica. O detalhamento, série a
série, está em `LICENSE-DADOS.md` e em
https://github.com/iosbilario/observatorio-taxas/blob/main/LICENSE-DADOS.md

- **Séries do Banco Central do Brasil (SGS)**: Open Data Commons Open
  Database License (ODbL) 1.0, com atribuição "Fonte: Banco Central do
  Brasil (SGS)". A ODbL exige atribuição e que bases derivadas publicadas
  fiquem sob a mesma licença.
- **Taxas de juros por instituição (serviço Olinda taxaJuros v2, Banco
  Central)**: ODbL 1.0, com atribuição "Fonte: Banco Central do Brasil".
- **Preços de combustíveis (Levantamento de Preços de Combustíveis da
  ANP)**: livre utilização, com atribuição "Fonte: Agência Nacional do
  Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de
  Combustíveis", nos termos do Plano de Dados Abertos da ANP 2026-2028 e
  do Decreto nº 8.777/2016.
- **Séries de outros produtores redistribuídas pelo SGS** (IPCA e INPC do
  IBGE, IGP-M e IGP-DI da FGV IBRE, CDI da B3, empregos formais do MTE,
  entre outras): o Observatório não as relicencia. O uso segue os termos
  de cada produtor, e qualquer reutilização deve citar o produtor e o
  canal (SGS do Banco Central).
- **Taxas dos títulos do Tesouro Direto** (no site, fora deste pacote):
  ODbL 1.0, com atribuição ao Tesouro Nacional.

## Atualização

O site coleta as séries ao longo do dia e os combustíveis a cada semana.
Este pacote é republicado uma vez por mês pelo workflow
`datasets-mensal.yml` do repositório, sempre a partir dos dados públicos
mais recentes do site. Para o dado do dia, use o site ou os arquivos em
https://observatoriodetaxas.tec.br/data/ (descritos na especificação
OpenAPI: https://observatoriodetaxas.tec.br/openapi.json).

## Como citar

> Fonte: Observatório de Taxas (observatoriodetaxas.tec.br), com dados do
> Banco Central do Brasil (SGS), do serviço Olinda do Banco Central e da
> ANP (Levantamento de Preços de Combustíveis). Pacote gerado em
> {gerado_em}.

## Links

- Site: https://observatoriodetaxas.tec.br
- Especificação OpenAPI dos arquivos de dados: https://observatoriodetaxas.tec.br/openapi.json
- Código e metodologia: https://github.com/iosbilario/observatorio-taxas
- Termos de uso dos dados: https://github.com/iosbilario/observatorio-taxas/blob/main/LICENSE-DADOS.md
"""


def carregar_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def montar_pacote(dados_dir, saida, kaggle_user):
    dados_dir = Path(dados_dir)
    saida = Path(saida)
    catalogo = carregar_json(dados_dir / "series.json")
    if not isinstance(catalogo, list) or not catalogo:
        raise SystemExit(f"Catálogo inesperado em {dados_dir / 'series.json'}")

    # Confere o pacote inteiro antes de copiar qualquer arquivo: se faltar
    # o histórico de uma série do catálogo, o pacote sairia mentindo o
    # conteúdo. Falha alto e não gera nada.
    faltando = []
    for item in catalogo:
        codigo = item["codigo"]
        for sufixo in ("_history.json", "_history.csv"):
            if not (dados_dir / f"{codigo}{sufixo}").is_file():
                faltando.append(f"{codigo}{sufixo}")
    for nome in ("taxas-juros.json", "taxas-juros.csv",
                 "combustiveis.json", "combustiveis.csv"):
        if not (dados_dir / nome).is_file():
            faltando.append(nome)
    if faltando:
        raise SystemExit(
            "Pacote abortado, faltam arquivos em "
            f"{dados_dir}: {', '.join(faltando)}")

    if saida.exists():
        shutil.rmtree(saida)
    saida.mkdir(parents=True)

    shutil.copy2(dados_dir / "series.json", saida / "series.json")
    for item in catalogo:
        codigo = item["codigo"]
        for sufixo in ("_history.json", "_history.csv"):
            # Na raiz do pacote, com o prefixo historicos-: a CLI do
            # Kaggle ignora subpastas no envio (ver o cabeçalho).
            shutil.copy2(dados_dir / f"{codigo}{sufixo}",
                         saida / f"historicos-{codigo}{sufixo}")
    for nome in ("taxas-juros.json", "taxas-juros.csv",
                 "combustiveis.json", "combustiveis.csv"):
        shutil.copy2(dados_dir / nome, saida / nome)
    shutil.copy2(RAIZ / "LICENSE-DADOS.md", saida / "LICENSE-DADOS.md")

    meta = {}
    if (dados_dir / "meta.json").is_file():
        meta = carregar_json(dados_dir / "meta.json")
    conferido_em = meta.get("gerado_em_fmt", "data não registrada")

    readme = README_MODELO.format(
        n_series=len(catalogo),
        gerado_em=date.today().isoformat(),
        conferido_em=conferido_em,
    )
    (saida / "README.md").write_text(readme, encoding="utf-8")

    if kaggle_user:
        dono = kaggle_user
    else:
        dono = "SEU-USUARIO-KAGGLE"
        print("AVISO: KAGGLE_USERNAME não informado; o id do "
              "dataset-metadata.json saiu com o marcador "
              f"{dono}/{SLUG}. A publicação regrava o id a partir do "
              "secret antes de enviar.", file=sys.stderr)
    metadados = {
        "title": TITULO_KAGGLE,
        "id": f"{dono}/{SLUG}",
        # O Kaggle cria dataset privado por padrão: sem este campo a
        # página nasce invisível para quem não é o dono (404 para
        # visitantes), como aconteceu na primeira publicação, em
        # 28/12/2026. A publicação também passa --public na criação.
        "isPrivate": False,
        "subtitle": SUBTITULO_KAGGLE,
        "description": DESCRICAO_KAGGLE.format(n_series=len(catalogo)),
        "licenses": [{"name": "ODbL-1.0"}],
        # Lista completa, como sai daqui. Nem toda palavra está no
        # catálogo de tags do Kaggle: na criação e na nova versão as
        # de fora só geram aviso e não viram tag, e na atualização de
        # metadados elas derrubam o comando, então a publicação
        # filtra as rejeitadas conhecidas só para o arquivo da
        # atualização (PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO em
        # publicar_datasets.py, com a evidência da rodada que
        # falhou).
        "keywords": [
            "economics",
            "brazil",
            "inflation",
            "interest rates",
            "open data",
            "banco central",
            "central bank",
            "fuel prices",
            "time series",
        ],
        "collaborators": [],
        "data": [],
        # Descrição de cada arquivo e descritores de colunas dos
        # tabulares. Na criação e em cada nova versão a CLI só
        # valida os caminhos contra o pacote; quem aplica os
        # resources é a atualização de metadados que a publicação
        # roda depois da subida (ver publicar_datasets.py).
        "resources": recursos_kaggle(catalogo),
    }
    (saida / "dataset-metadata.json").write_text(
        json.dumps(metadados, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")

    total = sum(p.stat().st_size for p in saida.rglob("*") if p.is_file())
    print(f"Pacote montado em {saida}: {len(catalogo)} séries, "
          f"{2 * len(catalogo)} arquivos de histórico, "
          f"{total / 1024:.0f} KiB no total.")
    return saida


def main():
    parser = argparse.ArgumentParser(
        description="Monta o pacote de dataset (Kaggle e Hugging Face) "
                    "a partir de docs/data/.")
    parser.add_argument("--dados", default=str(RAIZ / "docs" / "data"),
                        help="pasta com os dados públicos (padrão: docs/data)")
    parser.add_argument("--saida", default=str(RAIZ / "build" / "dataset"),
                        help="pasta do pacote (padrão: build/dataset)")
    parser.add_argument("--kaggle-user", default=os.environ.get(
        "KAGGLE_USERNAME", ""),
        help="usuário do Kaggle para o id do dataset "
             "(padrão: variável KAGGLE_USERNAME)")
    args = parser.parse_args()
    montar_pacote(args.dados, args.saida, args.kaggle_user)


if __name__ == "__main__":
    main()
