"""
fetch_backlinks.py — Coletor de backlinks (quem cita o Observatório).

Monta o snapshot de backlinks e grava no KV privado da admin
(admin.observatoriodetaxas.tec.br), via scripts/admin_privado.py, a partir de
três fontes gratuitas:

  1. Bing Webmaster Tools (API JSON): GetLinkCounts lista as páginas do site
     com links de entrada; GetUrlLinks lista, para cada uma, a página de
     origem e o texto âncora. A chave vem da variável de ambiente
     BING_WEBMASTER_API_KEY (secret do GitHub Actions) e nunca é gravada nem
     impressa: nem em log de erro, porque a URL da chamada carrega a chave.
  2. Registro conhecido (`data/backlinks-conhecidos.json`), editável à mão:
     citações conquistadas de propósito (diretórios, artigo, perfis) que não
     podem sumir da lista por limite de índice alheio.
  3. CSV do Search Console, se houver `data/backlinks-search-console.csv` no
     repositório. O relatório de Links do Search Console não tem API, então a
     importação é manual e opcional. Colunas aceitas: uma de origem (nome
     contendo "origem" ou "source") e uma de destino ("destino" ou "target");
     sem coluna de destino, o destino assumido é a página inicial.

O histórico nasce da comparação com o snapshot anterior: `primeira_vez_visto`
é preservado e `ultima_vez_visto` avança a cada coleta em que o link aparece.
Link que some de uma coleta completa do Bing continua na lista, marcado como
inativo, com a última data em que foi visto.

Nunca derruba o job e nunca apaga o que já existe:
  - sem chave e já havendo snapshot -> avisa e sai com código 0, sem tocar
    nos arquivos;
  - sem chave e sem snapshot -> gera a lista inicial só do registro conhecido
    (e do CSV, se houver), declarando que ainda não houve coleta do Bing;
  - erro de rede ou da API do Bing -> mantém o snapshot anterior inteiro.

Cobertura honesta: nenhuma fonte gratuita enxerga todos os backlinks. O Bing
vê o que o índice dele conhece, rede social fechada fica de fora e o Search
Console entrega amostra. A lista serve para acompanhar crescimento e descobrir
citação nova, não para auditar o total absoluto.

A coleta roda uma vez por semana num workflow próprio (backlinks.yml), fora do
robô horário das séries. O arquivo do workflow fica pronto em
`desenvolvimento/backlinks-workflow.yml` para ser copiado para
`.github/workflows/backlinks.yml` por quem tem permissão de workflow no repo.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

import admin_privado

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DATA_DIR = ROOT / "docs" / "data"  # espelho servido pelo GitHub Pages
CONHECIDOS_PATH = DATA_DIR / "backlinks-conhecidos.json"
CSV_PATH = DATA_DIR / "backlinks-search-console.csv"
STATS_PATH = DATA_DIR / "stats.json"

SITE_URL = "https://observatoriodetaxas.tec.br/"
DOMINIO_PROPRIO = "observatoriodetaxas.tec.br"
BING_BASE = "https://ssl.bing.com/webmaster/api.svc/json"
TIMEOUT = 30
MAX_PAGINAS_CONTAGEM = 50    # páginas de GetLinkCounts por coleta
MAX_PAGINAS_DETALHE = 20     # páginas de GetUrlLinks por página de destino
MAX_DESTINOS = 200           # páginas de destino expandidas por coleta

BRT = timezone(timedelta(hours=-3))


# --------------------------------------------------------------------------- #
# IO e normalização
# --------------------------------------------------------------------------- #
def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def ler_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — arquivo ausente ou ilegível vira "nada"
        return None


def dominio_de(url: str) -> str:
    host = (urlparse(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def chave_link(origem: str, destino: str) -> tuple[str, str]:
    def norm(u: str) -> str:
        p = urlparse((u or "").strip())
        caminho = p.path or "/"
        if caminho != "/":
            caminho = caminho.rstrip("/")
        return f"{(p.hostname or '').lower()}{caminho}"
    return norm(origem), norm(destino)


def link_base(origem: str, destino: str, ancora: str, fonte: str,
              tipo: str, visto_em: str) -> dict:
    return {
        "dominio": dominio_de(origem),
        "origem": origem.strip(),
        "destino": (destino or SITE_URL).strip(),
        "ancora": (ancora or "").strip(),
        "fontes": [fonte],
        "tipo": tipo or "",
        "primeira_vez_visto": visto_em,
        "ultima_vez_visto": visto_em,
        "ativo": True,
        "acessos_30d": 0,
    }


# --------------------------------------------------------------------------- #
# Fontes locais: registro conhecido e CSV do Search Console
# --------------------------------------------------------------------------- #
def links_conhecidos(hoje: str, path: Path | None = None) -> list[dict]:
    dados = ler_json(path or CONHECIDOS_PATH) or {}
    saida = []
    for item in dados.get("links") or []:
        origem = (item.get("origem") or "").strip()
        if not origem:
            continue
        visto = (item.get("visto_em") or hoje).strip()
        saida.append(link_base(origem, item.get("destino") or SITE_URL,
                               item.get("ancora") or "", "registro conhecido",
                               item.get("tipo") or "", visto))
    return saida


def links_csv(hoje: str, path: Path | None = None) -> list[dict]:
    caminho = path or CSV_PATH
    if not caminho.exists():
        return []
    saida = []
    try:
        texto = caminho.read_text(encoding="utf-8-sig")
    except Exception:  # noqa: BLE001
        return []
    leitor = csv.DictReader(texto.splitlines())
    campos = {c: c.lower() for c in (leitor.fieldnames or []) if c}

    def coluna(*trechos: str):
        for original, minusculo in campos.items():
            if any(t in minusculo for t in trechos):
                return original
        return None

    col_origem = coluna("origem", "source", "from", "linking")
    col_destino = coluna("destino", "target", "to", "linked")
    if col_origem is None and campos:
        col_origem = next(iter(campos))
    if col_origem is None:
        return []
    for linha in leitor:
        origem = (linha.get(col_origem) or "").strip()
        if not origem.startswith("http"):
            continue
        destino = (linha.get(col_destino) or "").strip() if col_destino else ""
        saida.append(link_base(origem, destino or SITE_URL, "",
                               "Search Console", "", hoje))
    return saida


# --------------------------------------------------------------------------- #
# Bing Webmaster Tools
# --------------------------------------------------------------------------- #
class Bing:
    def __init__(self, chave: str):
        self.chave = chave
        self.session = requests.Session()
        self.truncado = False

    def _get(self, metodo: str, params: dict) -> dict:
        # A chave vai na query, como a API exige. Erro aqui nunca imprime a
        # exceção crua, porque ela pode carregar a URL com a chave.
        resp = self.session.get(f"{BING_BASE}/{metodo}",
                                params={**params, "apikey": self.chave},
                                timeout=TIMEOUT)
        resp.raise_for_status()
        dados = resp.json()
        corpo = dados.get("d") if isinstance(dados, dict) else None
        return corpo if isinstance(corpo, dict) else {}

    def site_url(self) -> str:
        """URL exata da propriedade verificada, como o Bing a conhece."""
        try:
            corpo = self._get("GetUserSites", {})
        except Exception:  # noqa: BLE001 — cai para a URL padrão do site
            return SITE_URL
        sites = corpo.get("Sites") or corpo.get("sites") or []
        if isinstance(corpo, list):
            sites = corpo
        for s in sites if isinstance(sites, list) else []:
            url = (s.get("Url") or "") if isinstance(s, dict) else ""
            if dominio_de(url) == DOMINIO_PROPRIO:
                return url
        return SITE_URL

    def _paginas(self, metodo: str, params: dict, campo: str, teto: int) -> list[dict]:
        itens: list[dict] = []
        pagina, total = 0, 1
        while pagina < total:
            if pagina >= teto:
                self.truncado = True
                break
            corpo = self._get(metodo, {**params, "page": pagina})
            itens.extend(i for i in (corpo.get(campo) or []) if isinstance(i, dict))
            try:
                total = max(1, int(corpo.get("TotalPages") or 1))
            except (TypeError, ValueError):
                total = 1
            pagina += 1
        return itens

    def links(self, hoje: str) -> list[dict]:
        site = self.site_url()
        contagens = self._paginas("GetLinkCounts", {"siteUrl": site}, "Links",
                                  MAX_PAGINAS_CONTAGEM)
        destinos = [c.get("Url") for c in contagens if c.get("Url")]
        if len(destinos) > MAX_DESTINOS:
            self.truncado = True
            destinos = destinos[:MAX_DESTINOS]
        saida = []
        for destino in destinos:
            detalhes = self._paginas(
                "GetUrlLinks", {"siteUrl": site, "link": destino},
                "Details", MAX_PAGINAS_DETALHE)
            for d in detalhes:
                origem = (d.get("Url") or "").strip()
                if not origem or dominio_de(origem) == DOMINIO_PROPRIO:
                    continue
                saida.append(link_base(origem, destino,
                                       d.get("AnchorText") or "",
                                       "Bing Webmaster", "", hoje))
        return saida


# --------------------------------------------------------------------------- #
# Fusão, histórico e acessos
# --------------------------------------------------------------------------- #
def funde(listas: list[list[dict]], anterior: dict | None, hoje: str,
          coleta_completa: bool) -> list[dict]:
    """Junta as fontes, deduplica e preserva o histórico do snapshot anterior."""
    antigos = {}
    for l in (anterior or {}).get("links") or []:
        antigos[chave_link(l.get("origem", ""), l.get("destino", ""))] = l

    juntos: dict[tuple[str, str], dict] = {}
    for lista in listas:
        for novo in lista:
            k = chave_link(novo["origem"], novo["destino"])
            if k not in juntos:
                juntos[k] = dict(novo)
                continue
            atual = juntos[k]
            for f in novo["fontes"]:
                if f not in atual["fontes"]:
                    atual["fontes"].append(f)
            atual["ancora"] = atual["ancora"] or novo["ancora"]
            atual["tipo"] = atual["tipo"] or novo["tipo"]
            atual["primeira_vez_visto"] = min(atual["primeira_vez_visto"],
                                              novo["primeira_vez_visto"])
            atual["ultima_vez_visto"] = max(atual["ultima_vez_visto"],
                                            novo["ultima_vez_visto"])

    for k, link in juntos.items():
        velho = antigos.get(k)
        if velho:
            link["primeira_vez_visto"] = min(
                link["primeira_vez_visto"],
                velho.get("primeira_vez_visto") or link["primeira_vez_visto"])
            link["ancora"] = link["ancora"] or velho.get("ancora") or ""
            link["tipo"] = link["tipo"] or velho.get("tipo") or ""
        link["fontes"].sort()
        link["fonte"] = " + ".join(link["fontes"])
        link["ativo"] = True

    # Quem estava no snapshot anterior e não apareceu agora continua na lista.
    # Com coleta completa do Bing, entra como inativo. Coleta parcial ou só do
    # registro conhecido não aposenta ninguém: mantém o estado anterior.
    for k, velho in antigos.items():
        if k not in juntos:
            copia = dict(velho)
            if coleta_completa:
                copia["ativo"] = False
            copia.setdefault("fontes", [copia.get("fonte") or ""])
            copia["fonte"] = " + ".join(copia["fontes"])
            juntos[k] = copia

    return sorted(juntos.values(),
                  key=lambda l: (l["ultima_vez_visto"], l["dominio"], l["origem"]),
                  reverse=True)


# Origem do GoatCounter (nome agrupado ou domínio) -> domínio da citação.
# Sem isto, "Facebook" nunca casava com facebook.com e toda citação de rede
# social mostrava zero acesso.
ALIAS_DOMINIO = {"facebook": "facebook.com", "instagram": "instagram.com",
                 "linkedin": "linkedin.com", "github": "github.com",
                 "youtube": "youtube.com", "twitter": "x.com", "x": "x.com",
                 "l.facebook.com": "facebook.com", "m.facebook.com": "facebook.com",
                 "lm.facebook.com": "facebook.com", "lnkd.in": "linkedin.com",
                 "twitter.com": "x.com", "t.co": "x.com", "youtu.be": "youtube.com"}


def dominio_canonico(nome: str) -> str:
    n = (nome or "").strip().lower()
    if not n:
        return ""
    d = dominio_de("https://" + n) or n
    return ALIAS_DOMINIO.get(d, ALIAS_DOMINIO.get(n, d))


def acessos_por_dominio(stats: dict | None) -> dict[str, int]:
    """Origens externas dos últimos 30 dias, do snapshot do GoatCounter."""
    saida: dict[str, int] = {}
    externas = ((stats or {}).get("origens_30d") or {}).get("externas") or []
    for item in externas:
        d = dominio_canonico(item.get("nome") or "")
        if d:
            saida[d] = saida.get(d, 0) + int(item.get("acessos") or 0)
    return saida


def monta_snapshot(links: list[dict], hoje: date, ultima_coleta_bing: str | None,
                   truncado: bool) -> dict:
    stats = admin_privado.ler("stats") if admin_privado.modo_privado() else ler_json(STATS_PATH)
    acessos = acessos_por_dominio(stats)
    for link in links:
        link["acessos_30d"] = acessos.get(dominio_canonico(link["dominio"]), 0)
    # Citação que traz visita primeiro; inativo depois dos ativos.
    links = sorted(links, key=lambda l: (not l.get("ativo", True),
                                         -int(l.get("acessos_30d") or 0),
                                         l["dominio"], l["origem"]))
    ativos = [l for l in links if l.get("ativo", True)]
    corte = (hoje - timedelta(days=30)).isoformat()
    agora = datetime.now(BRT)
    return {
        "gerado_em": agora.isoformat(timespec="seconds"),
        "gerado_em_fmt": agora.strftime("%d/%m/%Y às %H:%M"),
        "ultima_coleta_bing": ultima_coleta_bing,
        "coleta_bing_truncada": truncado,
        "totais": {
            "dominios": len({l["dominio"] for l in ativos}),
            "backlinks": len(ativos),
            "novos_30d": len({l["dominio"] for l in ativos
                              if l["primeira_vez_visto"] >= corte}),
        },
        "links": links,
    }


def grava(snapshot: dict) -> None:
    if admin_privado.modo_privado():
        admin_privado.gravar("backlinks", snapshot)
        return
    write_json(DATA_DIR / "backlinks.json", snapshot)
    write_json(DOCS_DATA_DIR / "backlinks.json", snapshot)


# --------------------------------------------------------------------------- #
# Orquestração
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> None:
    argv = argv or []
    hoje = datetime.now(BRT).date()
    hoje_iso = hoje.isoformat()
    anterior = (admin_privado.ler("backlinks") if admin_privado.modo_privado()
                else ler_json(DATA_DIR / "backlinks.json"))
    chave = os.environ.get("BING_WEBMASTER_API_KEY", "").strip()

    if not chave or "--sem-bing" in argv:
        if anterior and "--sem-bing" not in argv:
            print("[info] BING_WEBMASTER_API_KEY não definida e já existe "
                  "snapshot: mantendo backlinks.json anterior.")
            return
        links = funde([links_conhecidos(hoje_iso), links_csv(hoje_iso)],
                      anterior, hoje_iso, coleta_completa=False)
        ultima_bing = (anterior or {}).get("ultima_coleta_bing")
        grava(monta_snapshot(links, hoje, ultima_bing, truncado=False))
        print(f"backlinks.json gravado sem coleta do Bing: {len(links)} "
              "link(s) do registro conhecido e do CSV, se houver.")
        return

    bing = Bing(chave)
    try:
        do_bing = bing.links(hoje_iso)
    except Exception as exc:  # noqa: BLE001 — sem a exceção crua: ela pode
        # carregar a URL da chamada, que leva a chave na query.
        print(f"[aviso] API do Bing falhou ({type(exc).__name__}): mantendo "
              "backlinks.json anterior, se houver.", file=sys.stderr)
        return

    links = funde([do_bing, links_conhecidos(hoje_iso), links_csv(hoje_iso)],
                  anterior, hoje_iso, coleta_completa=not bing.truncado)
    grava(monta_snapshot(links, hoje, hoje_iso, truncado=bing.truncado))
    print(f"backlinks.json gravado: {len(do_bing)} link(s) do Bing, "
          f"{len(links)} no total"
          + (" (coleta truncada nos tetos de paginação)." if bing.truncado else "."))


if __name__ == "__main__":
    main(sys.argv[1:])
