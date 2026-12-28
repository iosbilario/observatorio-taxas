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
#                            "isPrivate": false (dataset público)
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
        "licenses": [{"name": "ODbL-1.0"}],
        "keywords": [
            "economics",
            "brazil",
            "inflation",
            "interest rates",
            "open data",
            "banco central",
            "time series",
        ],
        "collaborators": [],
        "data": [],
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
