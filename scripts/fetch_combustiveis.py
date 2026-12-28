#!/usr/bin/env python3
"""
fetch_combustiveis.py — Coletor semanal dos preços de combustíveis da ANP.

Fonte: Levantamento de Preços de Combustíveis (LPC) da Agência Nacional do
Petróleo, Gás Natural e Biocombustíveis (ANP), pesquisa semanal de preços de
revenda publicada como dados abertos sob o Decreto nº 8.777/2016. Termos
conferidos em 27/12/2026: o Plano de Dados Abertos da ANP 2026-2028 tem por
objetivo ampliar a reutilização dos dados públicos e nenhum termo oficial
consultado proíbe a republicação; a atribuição à ANP é a exigência prática
e está em cada página da seção. Ver scripts/combustiveis_catalogo.py.

O que a coleta faz, a cada rodada:

  1. Lê a página das últimas semanas pesquisadas e baixa as planilhas
     agregadas (folhas BRASIL e ESTADOS) das SEIS semanas mais recentes.
     Relêr as semanas recentes é de propósito: a ANP corrige planilha já
     publicada e a versão mais recente é a que vale, então cada semana
     baixada substitui a mesma semana do retrato anterior.
  2. Baixa as quatro planilhas da série histórica agregada mensal (Brasil e
     estados, 2001-2012 e desde 2013) e reconstrói o histórico mensal: o
     Brasil inteiro, para os cinco produtos do catálogo; os estados só com
     gasolina comum e botijão, guardando os últimos 25 meses.
  3. Valida o retrato novo contra o catálogo (cinco produtos no Brasil, os
     27 estados com os dois produtos) e só então grava
     data/combustiveis.json, por arquivo temporário e troca. Qualquer falha
     aborta a coleta SEM tocar no retrato anterior: página com a semana
     passada é melhor que página com meia tabela.

As planilhas são .xlsx e o repositório não ganha dependência nova por
isso: o leitor abaixo usa só a biblioteca padrão (zipfile e
xml.etree), o bastante para as tabelas simples da ANP. Quem gera as
páginas é scripts/build_combustiveis.py, sem rede, a partir do retrato.

A coleta é semanal (.github/workflows/combustiveis.yml), em passo separado
da coleta horária do SGS: a ANP publica a pesquisa da semana, em geral, na
sexta-feira seguinte ao fim da semana pesquisada.

    python scripts/fetch_combustiveis.py
"""

from __future__ import annotations

import io
import json
import re
import sys
import time
import unicodedata
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import combustiveis_catalogo as cc  # noqa: E402

SAIDA = ROOT / "data" / "combustiveis.json"
TIMEOUT = 180          # as planilhas mensais de estados têm quase 3 MB
TENTATIVAS = 3
SEMANAS_RELIDAS = 6    # semanas recentes baixadas de novo a cada coleta
SEMANAS_GUARDADAS = 8  # semanas mantidas no retrato
MESES_ESTADO = 25      # meses de histórico mensal guardados por estado
BRT = timezone(timedelta(hours=-3))
CABECALHOS = {"User-Agent": "ObservatorioDeTaxas/1.0 (+https://observatoriodetaxas.tec.br)"}
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


# ---------------------------------------------------------------------------
# Leitor .xlsx mínimo (biblioteca padrão)
# ---------------------------------------------------------------------------

_FMT_DATA_BUILTIN = set(range(14, 23)) | {27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 45, 46, 47, 50, 57}
_EPOCH_XLSX = datetime(1899, 12, 30)


def _formatos_data(z: zipfile.ZipFile) -> set[int]:
    """Ids de formato de célula que representam data, pelo styles.xml."""
    try:
        raiz = ET.fromstring(z.read("xl/styles.xml"))
    except KeyError:
        return set()
    ids = set(_FMT_DATA_BUILTIN)
    for fmt in raiz.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}numFmt"):
        codigo = (fmt.get("formatCode") or "").lower()
        if any(t in codigo for t in ("yyyy", "yy", "dd", "mmm")):
            ids.add(int(fmt.get("numFmtId")))
    estilos = raiz.find("m:cellXfs", NS)
    data_por_estilo: set[int] = set()
    if estilos is not None:
        for i, xf in enumerate(estilos):
            if int(xf.get("numFmtId", "0")) in ids:
                data_por_estilo.add(i)
    return data_por_estilo


def _coluna(ref: str) -> int:
    """'C7' em 2 (índice de coluna, base zero)."""
    letras = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for c in letras:
        n = n * 26 + (ord(c) - 64)
    return n - 1


def ler_xlsx(conteudo: bytes) -> dict[str, list[list]]:
    """Lê um .xlsx simples e devolve {nome da folha: [[células], ...]}.

    Células de texto viram str, números viram float e células com formato
    de data viram datetime. É o bastante para as planilhas agregadas da
    ANP; não é um leitor de planilha de uso geral.
    """
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        nomes = set(z.namelist())
        compartilhados: list[str] = []
        if "xl/sharedStrings.xml" in nomes:
            raiz = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in raiz:
                compartilhados.append("".join(t.text or "" for t in si.iter(
                    "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")))
        estilos_data = _formatos_data(z)
        livro = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        destino = {rel.get("Id"): rel.get("Target") for rel in rels}
        folhas: dict[str, list[list]] = {}
        for folha in livro.find("m:sheets", NS):
            nome = folha.get("name")
            alvo = destino[folha.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
            caminho = "xl/" + alvo.lstrip("/").removeprefix("xl/")
            raiz = ET.fromstring(z.read(caminho))
            linhas: list[list] = []
            for tr in raiz.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
                celulas: list = []
                for c in tr:
                    idx = _coluna(c.get("r"))
                    while len(celulas) <= idx:
                        celulas.append(None)
                    tipo = c.get("t")
                    v = c.find("m:v", NS)
                    if tipo == "inlineStr":
                        is_ = c.find("m:is", NS)
                        valor = "".join(t.text or "" for t in is_.iter(
                            "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")) if is_ is not None else ""
                    elif v is None or v.text is None:
                        valor = None
                    elif tipo == "s":
                        valor = compartilhados[int(v.text)]
                    elif tipo in ("str", "e"):
                        valor = v.text
                    else:
                        numero = float(v.text)
                        estilo = int(c.get("s", "0"))
                        valor = (_EPOCH_XLSX + timedelta(days=numero)) if estilo in estilos_data else numero
                    celulas[idx] = valor
                linhas.append(celulas)
            folhas[nome] = linhas
        return folhas


def _norm(texto) -> str:
    """'PREÇO MÉDIO REVENDA' e 'PRECO MÉDIO REVENDA' viram a mesma chave."""
    if not isinstance(texto, str):
        return ""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", texto)
                         if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sem_acento).strip().upper()


def _tabela(linhas: list[list], ancora: str) -> tuple[dict[str, int], list[list]]:
    """Acha a linha de cabeçalho (primeira célula = âncora) e devolve
    ({nome normalizado da coluna: índice}, linhas de dados)."""
    for i, linha in enumerate(linhas):
        if linha and _norm(linha[0]) == ancora:
            colunas = {_norm(c): j for j, c in enumerate(linha) if _norm(c)}
            return colunas, linhas[i + 1:]
    raise RuntimeError(f"cabeçalho {ancora!r} não encontrado na planilha")


def _data_iso(valor) -> str:
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d")
    raise RuntimeError(f"data inesperada na planilha: {valor!r}")


def _num(valor) -> float | None:
    if isinstance(valor, (int, float)):
        return round(float(valor), 4)
    return None


# ---------------------------------------------------------------------------
# Baixar
# ---------------------------------------------------------------------------

def baixar(url: str) -> bytes:
    ultimo_erro: Exception | None = None
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, headers=CABECALHOS, timeout=TIMEOUT)
            r.raise_for_status()
            return r.content
        except requests.RequestException as erro:
            ultimo_erro = erro
            print(f"[aviso] {url} tentativa {tentativa}/{TENTATIVAS}: {erro}")
            if tentativa < TENTATIVAS:
                time.sleep(5 * tentativa)
    raise RuntimeError(f"falhou após {TENTATIVAS} tentativas: {url}: {ultimo_erro}")


def links_semanas(html: str) -> list[str]:
    """Os links das planilhas agregadas semanais, na ordem da página da ANP
    (a mais recente primeiro), sem repetir."""
    vistos: list[str] = []
    for url in re.findall(r'href="(https://www\.gov\.br/anp/[^"]*arquivos-lpc/[^"]*resumo_semanal_lpc_[^"]+\.xlsx)"', html):
        if url not in vistos:
            vistos.append(url)
    return vistos


# ---------------------------------------------------------------------------
# Semanal
# ---------------------------------------------------------------------------

def _linha_preco(linha: list, col: dict[str, int]) -> dict:
    return {
        "postos": int(linha[col["NUMERO DE POSTOS PESQUISADOS"]]),
        "unidade": str(linha[col["UNIDADE DE MEDIDA"]]).replace("R$/m3", "R$/m³"),
        "medio": _num(linha[col["PRECO MEDIO REVENDA"]]),
        "desvio": _num(linha[col["DESVIO PADRAO REVENDA"]]),
        "minimo": _num(linha[col["PRECO MINIMO REVENDA"]]),
        "maximo": _num(linha[col["PRECO MAXIMO REVENDA"]]),
    }


def semana_do_arquivo(conteudo: bytes) -> dict:
    """Uma planilha agregada semanal vira {inicio, fim, brasil, estados}."""
    folhas = ler_xlsx(conteudo)
    if "BRASIL" not in folhas or "ESTADOS" not in folhas:
        raise RuntimeError(f"folhas inesperadas na planilha semanal: {sorted(folhas)}")
    col, dados = _tabela(folhas["BRASIL"], "DATA INICIAL")
    brasil: dict[str, dict] = {}
    inicio = fim = None
    for linha in dados:
        if not linha or linha[col["PRODUTO"]] is None:
            continue
        produto = cc.POR_NOME_FONTE.get(_norm(linha[col["PRODUTO"]]))
        if produto is None:
            continue
        inicio = _data_iso(linha[col["DATA INICIAL"]])
        fim = _data_iso(linha[col["DATA FINAL"]])
        brasil[produto["chave"]] = _linha_preco(linha, col)
    col_e, dados_e = _tabela(folhas["ESTADOS"], "DATA INICIAL")
    estados: dict[str, dict] = {}
    for linha in dados_e:
        if not linha or linha[col_e["PRODUTO"]] is None:
            continue
        produto = cc.POR_NOME_FONTE.get(_norm(linha[col_e["PRODUTO"]]))
        estado = cc.POR_NOME_FONTE_ESTADO.get(_norm(linha[col_e["ESTADOS"]]))
        if produto is None or estado is None or produto["chave"] not in cc.PRODUTOS_ESTADO:
            continue
        entrada = estados.setdefault(estado["uf"], {"regiao": estado["regiao"]})
        entrada[produto["chave"]] = _linha_preco(linha, col_e)
    if inicio is None:
        raise RuntimeError("planilha semanal sem linhas dos produtos do catálogo")
    return {"inicio": inicio, "fim": fim, "brasil": brasil, "estados": estados}


# ---------------------------------------------------------------------------
# Mensal
# ---------------------------------------------------------------------------

def mensal_brasil(conteudo: bytes) -> dict[str, list[dict]]:
    """A série mensal do Brasil: {chave do produto: [{mes, medio, postos}]}."""
    folhas = ler_xlsx(conteudo)
    col, dados = _tabela(folhas[next(iter(folhas))], "MES")
    saida: dict[str, list[dict]] = {}
    for linha in dados:
        if not linha or linha[col["PRODUTO"]] is None:
            continue
        produto = cc.POR_NOME_FONTE.get(_norm(linha[col["PRODUTO"]]))
        medio = _num(linha[col["PRECO MEDIO REVENDA"]])
        if produto is None or medio is None:
            continue
        mes = linha[col["MES"]]
        saida.setdefault(produto["chave"], []).append({
            "mes": mes.strftime("%Y-%m") if isinstance(mes, datetime) else str(mes)[:7],
            "medio": medio,
            "postos": int(linha[col["NUMERO DE POSTOS PESQUISADOS"]]),
        })
    return saida


def mensal_estados(conteudo: bytes) -> dict[str, dict[str, list[dict]]]:
    """A série mensal dos estados, só gasolina comum e botijão:
    {uf: {chave do produto: [{mes, medio}]}}."""
    folhas = ler_xlsx(conteudo)
    col, dados = _tabela(folhas[next(iter(folhas))], "MES")
    saida: dict[str, dict[str, list[dict]]] = {}
    for linha in dados:
        if not linha or linha[col["PRODUTO"]] is None:
            continue
        produto = cc.POR_NOME_FONTE.get(_norm(linha[col["PRODUTO"]]))
        estado = cc.POR_NOME_FONTE_ESTADO.get(_norm(linha[col["ESTADO"]]))
        medio = _num(linha[col["PRECO MEDIO REVENDA"]])
        if produto is None or estado is None or medio is None or produto["chave"] not in cc.PRODUTOS_ESTADO:
            continue
        mes = linha[col["MES"]]
        saida.setdefault(estado["uf"], {}).setdefault(produto["chave"], []).append({
            "mes": mes.strftime("%Y-%m") if isinstance(mes, datetime) else str(mes)[:7],
            "medio": medio,
        })
    return saida


def _juntar_mensal(partes: list[dict[str, list[dict]]]) -> dict[str, list[dict]]:
    """Junta os arquivos mensais por produto, sem repetir mês (o arquivo
    mais novo da lista ganha) e em ordem de mês."""
    junto: dict[str, dict[str, dict]] = {}
    for parte in partes:
        for chave, pontos in parte.items():
            for p in pontos:
                junto.setdefault(chave, {})[p["mes"]] = p
    return {chave: [meses[m] for m in sorted(meses)] for chave, meses in junto.items()}


# ---------------------------------------------------------------------------
# Coleta
# ---------------------------------------------------------------------------

def validar(retrato: dict) -> None:
    """O retrato novo só é gravado se estiver completo contra o catálogo."""
    semanas = retrato["semanas"]
    if not semanas:
        raise SystemExit("retrato sem nenhuma semana")
    atual = semanas[max(semanas)]
    faltam = [p["chave"] for p in cc.PRODUTOS if p["chave"] not in atual["brasil"]]
    if faltam:
        raise SystemExit(f"semana {atual['inicio']} sem os produtos no Brasil: {faltam}")
    for estado in cc.ESTADOS:
        entrada = atual["estados"].get(estado["uf"])
        if not entrada or any(c not in entrada for c in cc.PRODUTOS_ESTADO):
            raise SystemExit(f"semana {atual['inicio']} sem gasolina ou botijão em {estado['uf']}")
    for p in cc.PRODUTOS:
        pontos = retrato["mensal"]["brasil"].get(p["chave"], [])
        if len(pontos) < 60:
            raise SystemExit(f"histórico mensal do Brasil curto demais para {p['chave']}: {len(pontos)}")
    for estado in cc.ESTADOS:
        for chave in cc.PRODUTOS_ESTADO:
            if not retrato["mensal"]["estados"].get(estado["uf"], {}).get(chave):
                raise SystemExit(f"histórico mensal vazio para {estado['uf']}/{chave}")


def coletar(anterior: dict | None) -> dict:
    html = baixar(cc.PAGINA_SEMANAS).decode("utf-8", "replace")
    urls = links_semanas(html)[:SEMANAS_RELIDAS]
    if not urls:
        raise RuntimeError("nenhum link de planilha semanal na página da ANP")
    semanas: dict[str, dict] = dict(anterior["semanas"]) if anterior else {}
    for url in urls:
        semana = semana_do_arquivo(baixar(url))
        semanas[semana["inicio"]] = semana
        print(f"semana {semana['inicio']} a {semana['fim']}: "
              f"{len(semana['brasil'])} produtos no Brasil, {len(semana['estados'])} estados")
    semanas = dict(sorted(semanas.items())[-SEMANAS_GUARDADAS:])

    brasil = _juntar_mensal([
        mensal_brasil(baixar(cc.ARQUIVOS_MENSAIS["brasil_2001_2012"])),
        mensal_brasil(baixar(cc.ARQUIVOS_MENSAIS["brasil_desde_2013"])),
    ])
    estados_parcial = [
        mensal_estados(baixar(cc.ARQUIVOS_MENSAIS["estados_2001_2012"])),
        mensal_estados(baixar(cc.ARQUIVOS_MENSAIS["estados_desde_2013"])),
    ]
    estados: dict[str, dict[str, list[dict]]] = {}
    for uf in cc.POR_UF:
        estados[uf] = {}
        for chave in cc.PRODUTOS_ESTADO:
            pontos = _juntar_mensal([{chave: p.get(uf, {}).get(chave, [])} for p in estados_parcial])[chave]
            estados[uf][chave] = pontos[-MESES_ESTADO:]
    retrato = {
        "fonte": {
            "nome": "Levantamento de Preços de Combustíveis (LPC)",
            "publicador": "Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP)",
            "pagina_semanas": cc.PAGINA_SEMANAS,
            "pagina_historica": cc.PAGINA_HISTORICA,
            "base_legal": "Decreto nº 8.777/2016 (Política de Dados Abertos do Poder Executivo federal)",
            "termos": ("Dados abertos, com reutilização livre e atribuição à ANP. A agência não "
                       "nomeia uma licença fechada para a série; o Plano de Dados Abertos da ANP "
                       "2026-2028 tem por objetivo ampliar a reutilização dos dados públicos."),
        },
        "coletado_em": datetime.now(BRT).strftime("%Y-%m-%d"),
        "semanas": semanas,
        "mensal": {"brasil": brasil, "estados": estados},
    }
    validar(retrato)
    return retrato


def main() -> int:
    anterior = None
    if SAIDA.exists():
        anterior = json.loads(SAIDA.read_text(encoding="utf-8"))
    retrato = coletar(anterior)
    texto = json.dumps(retrato, ensure_ascii=False, indent=1) + "\n"
    tmp = SAIDA.with_suffix(".json.tmp")
    tmp.write_text(texto, encoding="utf-8")
    tmp.replace(SAIDA)
    atual = retrato["semanas"][max(retrato["semanas"])]
    print(f"Retrato gravado em {SAIDA.relative_to(ROOT)}: semana atual {atual['inicio']} a "
          f"{atual['fim']}, {len(retrato['semanas'])} semanas guardadas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
