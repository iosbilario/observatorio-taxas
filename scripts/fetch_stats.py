"""
fetch_stats.py — Coletor de estatísticas de acesso (GoatCounter).

Fecha o ciclo do observatório também para o VOLUME DE ACESSO, no mesmo espírito
zero-custo do resto do projeto: o beacon do GoatCounter (injetado nas páginas por
build_pages.py / build_correcao.py e no docs/index.html) registra os acessos; este
robô puxa os números agregados da API pública do GoatCounter e os grava em
`data/stats.json` (espelhado em `docs/data/stats.json`, que é o que o GitHub Pages
serve). O painel `docs/admin/index.html` só lê esse JSON — nada roda no servidor.

Fontes de configuração:
  - `goatcounter_code` em config.yml  -> monta a URL da API.
  - variável de ambiente GOATCOUNTER_TOKEN -> autenticação (Bearer).

Nunca derruba o job:
  - sem token (secret não configurado) -> avisa e sai com código 0;
  - erro de rede / API fora do ar       -> avisa e sai com código 0 SEM
    sobrescrever um stats.json anterior válido.

API (OpenAPI em https://<code>.goatcounter.com/api.json):
  GET /api/v0/stats/total -> {total, stats:[{day, daily}, ...]}   (visitantes)
  GET /api/v0/stats/hits  -> {hits:[{path, count}, ...], more}     (por página)
  GET /api/v0/stats/{page} -> {stats:[{name, count}, ...], more}  (page = toprefs,
      browsers, systems, sizes, locations: origem, navegador, sistema, tela, país)

O que o painel mostra a mais (desde a v1.10.0):
  - comparação dos últimos 30 dias com os 30 anteriores;
  - acessos por hora nas últimas 48 h e média por hora do dia (pico);
  - "última hora registrada": a última hora cheia antes da coleta. Não é
    "online agora": a API agrupa por hora e a coleta roda a cada 6 h;
  - origem dos acessos, navegador, sistema, tamanho de tela e país (top 10);
  - acessos por seção do site (todas as seções, não só reajuste e correção).
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

import admin_privado

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yml"
DATA_DIR = ROOT / "data"
DOCS_DATA_DIR = ROOT / "docs" / "data"  # espelho servido pelo GitHub Pages

TIMEOUT = 30          # segundos por requisição
PAUSA = 0.7           # entre chamadas: a API do GoatCounter limita a taxa (429)
TENTATIVAS = 4        # por chamada, quando a API responde 429
HITS_LIMIT = 200      # teto da API por chamada; cobre todas as páginas do site
DIAS_JANELA = 30      # janela "recente" e da série diária

# "All-time": o SaaS do GoatCounter recusa (404) janelas muito largas em
# /stats/total. Tentamos estas janelas (em dias) da maior para a menor e usamos
# a PRIMEIRA que a API aceitar — para um site novo, a maior já responde.
JANELAS_ALL_TIME = (3650, 365, 90, 35)

# Brasil sem horário de verão desde 2019 -> offset fixo, sem depender de tzdata.
BRT = timezone(timedelta(hours=-3))

# Prefixos de slug -> nome de exibição do índice (reajuste e correção).
IDX_NOMES = {"ipca": "IPCA", "igpm": "IGP-M", "inpc": "INPC", "igpdi": "IGP-DI"}

TOP_DETALHE = 10      # itens por lista de origem, navegador, sistema, tela, país
LIMITE_DETALHE = 100  # pede mais que o top 10: a API separa campanhas por
                      # origem e meio, e a soma por nome vem antes do corte
DETALHES = {"origens": "toprefs", "navegadores": "browsers", "sistemas": "systems",
            "telas": "sizes", "paises": "locations", "campanhas": "campaigns"}

# Seções do site pelo começo do path (depois da base). A ordem importa: a
# primeira que casar vence ("reajuste/evolucao" antes de "reajuste").
SECOES = [
    ("Evolução do contrato", ("reajuste/evolucao",)),
    ("Reajuste", ("reajuste",)),
    ("Correção", ("correcao",)),
    ("Indicadores", ("indicadores",)),
    ("Comparador", ("comparador",)),
    ("Simulador de CDI", ("simulador-cdi",)),
    ("VAR da Economia", ("var.html",)),
    ("Notícias", ("noticias",)),
    ("Divulgações", ("divulgacoes", "feed.xml")),
    ("Calendário", ("calendario",)),
    ("O que mudou", ("mudancas",)),
    ("Versão histórica", ("historico",)),
    ("Guias", ("guias",)),
    ("Rebobinar", ("rebobinar.html",)),
    ("Embeds", ("embed.html", "retransmissora.html")),
    ("MCP", ("mcp",)),
    ("Institucional", ("sobre", "apoie", "privacidade", "termos")),
    ("Admin", ("admin",)),
]


# --------------------------------------------------------------------------- #
# Config / IO
# --------------------------------------------------------------------------- #
def load_code() -> str:
    try:
        cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
        return str(cfg.get("goatcounter_code", "")).strip()
    except Exception as exc:  # noqa: BLE001 — config ilegível não deve quebrar o job
        print(f"[aviso] não consegui ler config.yml: {exc}", file=sys.stderr)
        return ""


def write_json(path: Path, payload) -> None:
    """JSON estável (UTF-8, indentado, chaves ordenadas) p/ git diff limpo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


# --------------------------------------------------------------------------- #
# Cliente da API do GoatCounter
# --------------------------------------------------------------------------- #
def rfc3339(dt: datetime) -> str:
    """Timestamp arredondado à hora, como a API pede (start/end)."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00:00Z")


# /stats/sizes traz o nome vazio e só o id da faixa de largura.
TELAS = {"phone": "Celular", "largephone": "Celular grande", "tablet": "Tablet",
         "desktop": "Computador", "desktophd": "Computador (tela grande)", "unknown": "Desconhecido"}
# /stats/locations traz o nome do país em inglês.
PAISES = {"Brazil": "Brasil", "United States": "Estados Unidos", "Portugal": "Portugal", "Spain": "Espanha",
          "Argentina": "Argentina", "Germany": "Alemanha", "France": "França", "United Kingdom": "Reino Unido",
          "Canada": "Canadá", "Mexico": "México", "Netherlands": "Países Baixos", "Italy": "Itália",
          "Ireland": "Irlanda", "Japan": "Japão", "China": "China", "India": "Índia", "Chile": "Chile",
          "Colombia": "Colômbia", "Uruguay": "Uruguai", "Paraguay": "Paraguai", "Peru": "Peru",
          "Switzerland": "Suíça", "Belgium": "Bélgica", "Singapore": "Singapura", "Australia": "Austrália",
          "Russia": "Rússia", "Sweden": "Suécia", "Finland": "Finlândia", "Poland": "Polônia",
          "Turkey": "Turquia", "Türkiye": "Turquia", "United Arab Emirates": "Emirados Árabes Unidos",
          "Austria": "Áustria", "Norway": "Noruega", "Denmark": "Dinamarca", "Greece": "Grécia",
          "Czechia": "Tchéquia", "Czech Republic": "Tchéquia", "Hungary": "Hungria", "Romania": "Romênia",
          "Ukraine": "Ucrânia", "Israel": "Israel", "Saudi Arabia": "Arábia Saudita", "South Africa": "África do Sul",
          "Angola": "Angola", "Mozambique": "Moçambique", "Cape Verde": "Cabo Verde", "Cabo Verde": "Cabo Verde",
          "Bolivia": "Bolívia", "Venezuela": "Venezuela", "Ecuador": "Equador", "Panama": "Panamá",
          "Costa Rica": "Costa Rica", "Dominican Republic": "República Dominicana", "Cuba": "Cuba",
          "Guatemala": "Guatemala", "New Zealand": "Nova Zelândia", "South Korea": "Coreia do Sul",
          "Korea, Republic of": "Coreia do Sul", "Hong Kong": "Hong Kong", "Taiwan": "Taiwan",
          "Indonesia": "Indonésia", "Philippines": "Filipinas", "Vietnam": "Vietnã", "Thailand": "Tailândia",
          "Malaysia": "Malásia", "Pakistan": "Paquistão", "Bangladesh": "Bangladesh", "Egypt": "Egito",
          "Nigeria": "Nigéria", "Morocco": "Marrocos", "Luxembourg": "Luxemburgo",
          "(unknown)": "Desconhecido", "": "Desconhecido"}


def nome_detalhe(pagina: str, s: dict) -> str:
    """Nome legível de um item de /stats/{pagina}, em português."""
    nome = (s.get("name") or "").strip()
    if pagina == "sizes":
        return TELAS.get(str(s.get("id") or "").strip(), nome or "Desconhecido")
    if pagina == "locations":
        return PAISES.get(nome, nome)
    if pagina == "toprefs" and not nome:
        return "Acesso direto ou sem origem"
    return nome or "Desconhecido"


def soma_detalhe(pagina: str, itens: list[dict]) -> list[dict]:
    """Top de /stats/{pagina} somado pelo nome de exibição.

    A API devolve uma entrada por combinação que ela distingue e o nome
    guardado nem sempre é essa combinação: em campaigns, a mesma campanha
    (bio) vem separada por origem e meio; em locations, grafias diferentes
    (Turkey e Türkiye) viram o mesmo país em português. Sem somar, o admin
    mostrava a campanha bio em três linhas, 3, 1 e 1, em vez de 5.
    """
    soma: dict[str, int] = {}
    for s in itens:
        k = nome_detalhe(pagina, s)
        soma[k] = soma.get(k, 0) + int(s.get("count") or 0)
    ordenado = sorted(soma.items(), key=lambda x: (-x[1], x[0]))
    return [{"nome": k, "acessos": v} for k, v in ordenado[:TOP_DETALHE]]


# Origem dos acessos: o painel separa quem veio de fora, quem chegou sem
# referência (link digitado, app, favorito) e a navegação dentro do próprio site.
DOMINIO_PROPRIO = "observatoriodetaxas.tec.br"
LIMITE_ORIGENS = 100   # pede mais que o top 10 para classificar e fechar o total

# Funis medidos com eventos do GoatCounter (desde 27/11/2026): página de
# entrada, clique no convite, página da ferramenta e cálculo feito pela pessoa.
EVENTOS_DESDE = "2026-11-27"
FUNIS = [
    {"id": "cdi", "nome": "CDI → simulador", "etapas": [
        ("pagina", "indicadores/cdi", "Visitantes da página do CDI"),
        ("evento", "cta-simulador-cdi", "Clicaram em \u201cSimule quanto R$ 1.000 rende\u201d"),
        ("pagina", "simulador-cdi", "Visitantes do simulador"),
        ("evento", "resultado-simulador-cdi", "Viram o resultado inicial (sem mexer)"),
        ("evento", "calculo-simulador-cdi", "Mexeram no simulador e calcularam"),
    ]},
    {"id": "igpm", "nome": "IGP-M → reajuste", "etapas": [
        ("pagina", "indicadores/igp-m", "Visitantes da página do IGP-M"),
        ("evento", "cta-reajuste-igpm", "Clicaram em \u201cCalcule o reajuste do aluguel\u201d"),
        ("prefixo", "reajuste/igpm-", "Visitantes das páginas de reajuste pelo IGP-M"),
        ("evento", "calculo-reajuste-igpm", "Calcularam um reajuste pelo IGP-M"),
    ]},
]


def tipo_origem(nome: str) -> str:
    n = (nome or "").strip().lower()
    if not n:
        return "direto"
    if n == DOMINIO_PROPRIO or n.startswith(DOMINIO_PROPRIO + "/") or n.endswith("." + DOMINIO_PROPRIO):
        return "interno"
    return "externo"


# Mesma origem com grafias diferentes (www., caminho, maiúsculas) vira uma só
# linha. Os nomes que o GoatCounter já agrupa ("Google", "Yahoo") ficam como estão.
ALIAS_ORIGEM = {"bing.com": "Bing", "google.com": "Google", "chatgpt.com": "chatgpt.com",
                "duckduckgo.com": "DuckDuckGo", "yahoo.com": "Yahoo", "search.yahoo.com": "Yahoo",
                # Mesma rede, grafias diferentes: domínio e nome agrupado somam.
                "facebook.com": "Facebook", "m.facebook.com": "Facebook",
                "l.facebook.com": "Facebook", "lm.facebook.com": "Facebook",
                "instagram.com": "Instagram", "linkedin.com": "LinkedIn",
                "lnkd.in": "LinkedIn", "x.com": "X", "twitter.com": "X",
                "t.co": "X", "youtube.com": "YouTube", "youtu.be": "YouTube",
                "github.com": "GitHub"}


def nome_origem(nome: str) -> str:
    """Chave de agrupamento de uma origem: host sem esquema, sem www. e sem caminho."""
    n = (nome or "").strip()
    if not n:
        return ""
    h = n.lower()
    for pre in ("https://", "http://"):
        if h.startswith(pre):
            h = h[len(pre):]
    h = h.split("/")[0].split("?")[0].split(":")[0]
    if h.startswith("www."):
        h = h[4:]
    if "." not in h:            # nome agrupado pelo GoatCounter (Google, Yahoo...)
        return ALIAS_ORIGEM.get(h, {"facebook": "Facebook", "instagram": "Instagram",
                                    "linkedin": "LinkedIn", "twitter": "X",
                                    "youtube": "YouTube", "github": "GitHub"}.get(h, n))
    return ALIAS_ORIGEM.get(h, h)


def soma_origens(itens: list[dict]) -> list[dict]:
    """Soma os acessos de cada origem depois de normalizar o nome."""
    soma: dict[str, int] = {}
    for i in itens:
        k = nome_origem(i["nome"])
        soma[k] = soma.get(k, 0) + i["acessos"]
    return [{"nome": k, "acessos": v} for k, v in sorted(soma.items(), key=lambda x: (-x[1], x[0]))]


def campanhas_detalhe(itens: list[dict]) -> list[dict]:
    """Campanha por rede: combinação campanha + origem + meio, somada.

    A API de campaigns pode devolver só name/count; quando devolver também
    origem/meio (source/medium ou utm_source/utm_medium), a combinação fica
    guardada para a admin comparar LinkedIn, Facebook e Instagram por
    notícia. Sem esses campos, origem e meio vão vazios, sem inventar rede.
    """
    soma: dict[tuple[str, str, str], int] = {}
    for i in itens or []:
        campanha = str(i.get("name") or i.get("campaign") or "").strip() or "Desconhecido"
        origem = str(i.get("source") or i.get("utm_source") or i.get("ref") or "").strip()
        meio = str(i.get("medium") or i.get("utm_medium") or "").strip()
        if origem:
            origem = nome_origem(origem) or origem
        k = (campanha, origem, meio)
        soma[k] = soma.get(k, 0) + int(i.get("count") or 0)
    ordenado = sorted(soma.items(), key=lambda x: (-x[1], x[0]))
    return [{"campanha": c, "origem": o, "meio": m, "acessos": v}
            for (c, o, m), v in ordenado[:30]]


def resume_origens(itens: list[dict], completo: bool, visitantes: int) -> dict:
    """Origens separadas em externo, direto e interno, com o denominador explícito.

    itens = [{nome, acessos}] cru de /stats/toprefs (nome vazio = sem referência).
    'outros_externos' só é calculado quando a API devolveu a lista inteira
    (completo), porque só então a soma fecha.
    """
    soma = {"externo": 0, "direto": 0, "interno": 0}
    externas = []
    for i in soma_origens(itens):
        k = tipo_origem(i["nome"])
        soma[k] += i["acessos"]
        if k == "externo":
            externas.append(i)
    top = sorted(externas, key=lambda i: -i["acessos"])[:TOP_DETALHE]
    return {
        "denominador": visitantes,
        "completo": completo,
        "totais": soma,
        "externas": top,
        "outros_externos": soma["externo"] - sum(i["acessos"] for i in top) if completo else None,
    }


def norm_path(path: str) -> str:
    p = (path or "").split("?")[0].split("#")[0].lower().strip("/")
    if p.startswith("observatorio-taxas"):
        p = p[len("observatorio-taxas"):].strip("/")
    return p[:-len("/index.html")] if p.endswith("/index.html") else p


def funis(paginas: list[dict], eventos: list[dict]) -> list[dict]:
    """Contagem de cada etapa dos funis. São visitantes por página ou por
    evento, contados separadamente: não é uma taxa de conversão exata."""
    por_pagina: dict[str, int] = {}
    for h in paginas:
        k = norm_path(h["path"])
        por_pagina[k] = por_pagina.get(k, 0) + h["count"]
    por_evento = {h["path"].strip("/"): h["count"] for h in eventos}
    saida = []
    for f in FUNIS:
        etapas = []
        for tipo, chave, rotulo in f["etapas"]:
            if tipo == "pagina":
                n = por_pagina.get(chave, 0)
            elif tipo == "prefixo":
                n = sum(v for k, v in por_pagina.items() if k.startswith(chave))
            else:
                n = por_evento.get(chave, 0)
            etapas.append({"tipo": tipo, "chave": chave, "rotulo": rotulo, "visitantes": n})
        saida.append({"id": f["id"], "nome": f["nome"], "etapas": etapas})
    return saida


class GoatCounter:
    def __init__(self, code: str, token: str):
        self.base = f"https://{code}.goatcounter.com/api/v0"
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        })
        self.houve_sucesso = False  # ao menos uma chamada 200? (evita clobber)
        self.falhas: list[str] = []  # chamadas que falharam nesta coleta

    def _get(self, endpoint: str, params: dict) -> dict:
        for tentativa in range(TENTATIVAS):
            time.sleep(PAUSA)
            resp = self.session.get(f"{self.base}{endpoint}", params=params, timeout=TIMEOUT)
            if getattr(resp, "status_code", 200) != 429 or tentativa == TENTATIVAS - 1:
                break
            espera = resp.headers.get("Retry-After") if hasattr(resp, "headers") else None
            try:
                espera = float(espera)
            except (TypeError, ValueError):
                espera = 5.0 * (tentativa + 1)
            print(f"[aviso] {endpoint}: 429, nova tentativa em {espera:.0f} s", file=sys.stderr)
            time.sleep(min(espera, 30))
        resp.raise_for_status()
        data = resp.json()
        self.houve_sucesso = True
        return data if isinstance(data, dict) else {}

    def total(self, start: str, end: str) -> tuple[bool, int, list[dict]]:
        """(ok, visitantes no período, série diária [{data, acessos}, ...]).

        ok=False se a chamada não retornou 200 — o chamador usa isso para tentar
        janelas menores no 'all-time' (o SaaS 404a janelas muito largas).
        """
        try:
            data = self._get("/stats/total", {"start": start, "end": end})
        except Exception as exc:  # noqa: BLE001
            print(f"[aviso] /stats/total ({start}..{end}) falhou: {exc}", file=sys.stderr)
            return False, 0, []
        total = int(data.get("total") or 0)
        diaria = [
            {"data": s.get("day"), "acessos": int(s.get("daily") or 0),
             "por_hora": [int(x or 0) for x in (s.get("hourly") or [])][:24]}
            for s in (data.get("stats") or []) if s.get("day")
        ]
        return True, total, diaria

    def detalhe(self, pagina: str, start: str, end: str) -> list[dict]:
        """Top de /stats/{pagina} (browsers, sizes...): [{nome, acessos}, ...]."""
        itens, _ = self.detalhe_cru(pagina, start, end, LIMITE_DETALHE)  # None = falhou
        if itens is None:
            return None
        return soma_detalhe(pagina, itens)

    def detalhe_cru(self, pagina: str, start: str, end: str, limite: int) -> tuple[list[dict], bool | None]:
        """(itens crus de /stats/{pagina}, completo?). completo=None se falhou."""
        try:
            data = self._get(f"/stats/{pagina}", {"start": start, "end": end, "limit": limite})
        except Exception as exc:  # noqa: BLE001
            print(f"[aviso] /stats/{pagina} falhou: {exc}", file=sys.stderr)
            self.falhas.append(pagina)
            return None, None
        return list(data.get("stats") or []), not data.get("more")

    def hits(self, start: str, end: str) -> list[dict]:
        """Páginas do período: [{path, count}, ...] (até HITS_LIMIT)."""
        return self.hits_e_completo(start, end)[0]

    def hits_e_completo(self, start: str, end: str) -> tuple[list[dict], bool | None]:
        """(páginas do período, a lista veio inteira?). None = a chamada falhou."""
        try:
            data = self._get("/stats/hits",
                             {"start": start, "end": end, "limit": HITS_LIMIT})
        except Exception as exc:  # noqa: BLE001
            print(f"[aviso] /stats/hits falhou: {exc}", file=sys.stderr)
            self.falhas.append("hits")
            return [], None
        if data.get("more"):
            print(f"[aviso] mais de {HITS_LIMIT} páginas distintas; a cauda longa "
                  "foi truncada (não afeta grupos nem o Top 15).", file=sys.stderr)
        return [
            {"path": h.get("path") or "", "count": int(h.get("count") or 0), "event": bool(h.get("event"))}
            for h in (data.get("hits") or [])
        ], not data.get("more")


# --------------------------------------------------------------------------- #
# Agregação por recurso
# --------------------------------------------------------------------------- #
def _seg_apos(path: str, marcador: str) -> str:
    """Primeiro segmento após '<marcador>' no path (ex.: 'ipca-junho-2026')."""
    i = path.find(marcador)
    if i == -1:
        return ""
    resto = path[i + len(marcador):].strip("/")
    return resto.split("/")[0] if resto else ""


def classificar(path: str) -> tuple[str | None, str | None]:
    """Mapeia um path para (grupo, índice). grupo None = fora dos grupos nomeados.

    Tolerante ao prefixo de base do GitHub Pages (/observatorio-taxas/...),
    a querystrings e a variações com/sem barra final.
    """
    p = (path or "").split("?")[0].split("#")[0].lower()
    if "/reajuste/" in p or p.endswith("/reajuste"):
        return "Reajuste", IDX_NOMES.get(_seg_apos(p, "/reajuste/").split("-")[0])
    if "/correcao/" in p or p.endswith("/correcao"):
        return "Correção", IDX_NOMES.get(_seg_apos(p, "/correcao/"))
    if "/admin/" in p or p.endswith("/admin"):
        return "Admin", None
    # Raiz do site (com ou sem o prefixo do repositório) -> Home.
    segs = [s for s in p.split("/") if s and s != "index.html"]
    if segs and segs[0] == "observatorio-taxas":
        segs = segs[1:]
    if not segs:
        return "Home", None
    return None, None  # conta no total/top, mas fora dos grupos nomeados


def secao(path: str) -> str:
    """Seção do site de um path (Home, Reajuste, Indicadores...; 'Outras')."""
    p = (path or "").split("?")[0].split("#")[0].lower().strip("/")
    if p.startswith("observatorio-taxas"):
        p = p[len("observatorio-taxas"):].strip("/")
    if p in ("", "index.html"):
        return "Home"
    for nome, prefixos in SECOES:
        if any(p == x or p.startswith(x + "/") or p.startswith(x + "?") for x in prefixos):
            return nome
    return "Outras"


def agrega_secoes(hits: list[dict]) -> list[dict]:
    """[{secao, acessos}] em ordem decrescente, só as que tiveram acesso."""
    soma: dict[str, int] = {}
    for h in hits:
        s = secao(h["path"])
        soma[s] = soma.get(s, 0) + h["count"]
    return [{"secao": s, "acessos": n} for s, n in sorted(soma.items(), key=lambda x: (-x[1], x[0])) if n]


def por_hora(serie: list[dict], agora_brt: datetime) -> tuple[list[dict], dict | None, list[float]]:
    """(últimas 48 h, última hora cheia, média por hora do dia nos dias da série).

    As horas vêm de /stats/total, no fuso do site (America/Sao_Paulo). A hora
    em andamento na coleta fica de fora: ainda não está completa.
    """
    horas = []
    for d in serie:
        for h, n in enumerate(d.get("por_hora") or []):
            horas.append((f"{d['data']}T{h:02d}:00", n))
    corte = agora_brt.strftime("%Y-%m-%dT%H:00")
    cheias = [(k, n) for k, n in horas if k < corte]
    ult48 = [{"hora": k, "acessos": n} for k, n in cheias[-48:]]
    ultima = {"hora": cheias[-1][0], "acessos": cheias[-1][1]} if cheias else None
    dias = [d for d in serie if len(d.get("por_hora") or []) == 24]
    media = [round(sum(d["por_hora"][h] for d in dias) / len(dias), 2) if dias else 0.0 for h in range(24)]
    return ult48, ultima, media


def agrega_grupos(hits: list[dict]) -> dict:
    grupos = {
        "Home": {"acessos": 0, "sub": {}},
        "Reajuste": {"acessos": 0, "sub": {n: 0 for n in IDX_NOMES.values()}},
        "Correção": {"acessos": 0, "sub": {n: 0 for n in IDX_NOMES.values()}},
        "Admin": {"acessos": 0, "sub": {}},
    }
    for h in hits:
        grupo, idx = classificar(h["path"])
        if grupo is None:
            continue
        grupos[grupo]["acessos"] += h["count"]
        if idx:
            grupos[grupo]["sub"][idx] += h["count"]
    return grupos


# --------------------------------------------------------------------------- #
# Orquestração
# --------------------------------------------------------------------------- #
STATS_MIN_HORAS = 6  # o monitor tenta de hora em hora, as estatísticas seguem de 6 em 6


def stats_recente(agora: datetime) -> bool:
    """True quando o stats.json guardado tem menos de STATS_MIN_HORAS.

    Sem este limite, cada tentativa horária do monitor regravaria o
    stats.json com a hora nova e viraria um commit, mesmo sem série nova.
    """
    try:
        if admin_privado.modo_privado():
            anterior = admin_privado.ler("stats") or {}
        else:
            anterior = json.loads((DATA_DIR / "stats.json").read_text(encoding="utf-8"))
        gerado = datetime.fromisoformat(str(anterior.get("gerado_em", "")))
    except (OSError, ValueError):
        return False
    return agora - gerado < timedelta(hours=STATS_MIN_HORAS)


def main() -> None:
    token = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    if not token:
        print("[info] GOATCOUNTER_TOKEN não definido — pulando coleta de acessos "
              "(configure o secret para ativar o painel /admin/).")
        return  # exit 0: não pode quebrar o job de quem não configurou o secret

    code = load_code()
    if not code:
        print("[info] goatcounter_code vazio em config.yml — nada a coletar.")
        return

    agora = datetime.now(timezone.utc)
    if stats_recente(agora):
        print("[info] estatísticas coletadas há menos de 6 horas, mantendo o stats.json atual.")
        return
    fim = rfc3339(agora)
    ini_30d = rfc3339(agora - timedelta(days=DIAS_JANELA))

    gc = GoatCounter(code, token)

    # All-time: acha a MAIOR janela que a API aceita (candidatos decrescentes).
    # A janela encontrada vira também o start dos hits all-time, p/ coerência.
    ini_tudo, vis_tudo = None, 0
    for dias in JANELAS_ALL_TIME:
        cand = rfc3339(agora - timedelta(days=dias))
        ok, total_v, _ = gc.total(cand, fim)
        if ok:
            ini_tudo, vis_tudo = cand, total_v
            break
    if ini_tudo is None:                 # nenhuma janela grande passou -> 30 dias
        ini_tudo = ini_30d
        _, vis_tudo, _ = gc.total(ini_tudo, fim)

    _, vis_30d, serie_diaria = gc.total(ini_30d, fim)
    ini_60d = rfc3339(agora - timedelta(days=2 * DIAS_JANELA))
    _, vis_30d_ant, _ = gc.total(ini_60d, ini_30d)
    hits_tudo = gc.hits(ini_tudo, fim)
    hits_30d = gc.hits(ini_30d, fim)
    detalhes = {chave: gc.detalhe(pagina, ini_30d, fim) for chave, pagina in DETALHES.items()
                if chave not in ("origens", "campanhas")}
    camp_cru, _camp_completo = gc.detalhe_cru("campaigns", ini_30d, fim, LIMITE_DETALHE)
    detalhes["campanhas"] = soma_detalhe("campaigns", camp_cru) if camp_cru is not None else None
    camp_detalhe = campanhas_detalhe(camp_cru) if camp_cru is not None else None
    refs, refs_completo = gc.detalhe_cru("toprefs", ini_30d, fim, LIMITE_ORIGENS)
    refs = refs or []
    origens = [{"nome": (s.get("name") or "").strip(), "acessos": int(s.get("count") or 0)} for s in refs]
    detalhes["origens"] = [{"nome": nome_detalhe("toprefs", {"name": o["nome"]}), "acessos": o["acessos"]}
                           for o in soma_origens(origens)[:TOP_DETALHE]]
    # Funis: páginas, cliques e cálculos na MESMA janela, desde o início da
    # medição dos eventos (não 30 dias). Janela curta = poucas páginas, e a
    # API indica se a lista veio inteira.
    ini_funil_dt = max(datetime.fromisoformat(EVENTOS_DESDE).replace(tzinfo=BRT), agora - timedelta(days=DIAS_JANELA))
    hits_funil, funil_completo = gc.hits_e_completo(rfc3339(ini_funil_dt), fim)
    # Eventos (cliques e cálculos) chegam em /stats/hits com event=true: saem das
    # contagens de páginas e vão só para os funis.
    hits_tudo = [h for h in hits_tudo if not h.get("event")]
    hits_30d = [h for h in hits_30d if not h.get("event")]

    if not gc.houve_sucesso:
        # API inteira indisponível: não sobrescreve um stats.json anterior bom.
        print("[aviso] API do GoatCounter indisponível — mantendo stats.json anterior "
              "(se houver) e saindo sem erro.", file=sys.stderr)
        return

    pv_tudo = sum(h["count"] for h in hits_tudo)
    pv_30d = sum(h["count"] for h in hits_30d)
    top = sorted(hits_tudo, key=lambda h: h["count"], reverse=True)[:15]

    agora_brt = agora.astimezone(BRT)
    ult48, ultima_hora, media_hora = por_hora(serie_diaria, agora_brt)
    stats = {
        "gerado_em": agora_brt.isoformat(timespec="seconds"),
        "gerado_em_fmt": agora_brt.strftime("%d/%m/%Y às %H:%M"),
        "timezone": "America/Sao_Paulo (UTC-3)",
        "site": code,
        # "acessos" = soma de visitantes por página (page-level); "visitantes" =
        # visitantes únicos do período (a API do GoatCounter conta por visitante).
        "totais": {
            "all_time": {"acessos": pv_tudo, "visitantes": vis_tudo},
            "ultimos_30d": {"acessos": pv_30d, "visitantes": vis_30d},
            "30d_anteriores": {"visitantes": vis_30d_ant},
        },
        "grupos": agrega_grupos(hits_tudo),
        "secoes_30d": agrega_secoes(hits_30d),
        "top_paginas": top,
        "top_paginas_30d": sorted(hits_30d, key=lambda h: h["count"], reverse=True)[:15],
        "serie_diaria": [{"data": d["data"], "acessos": d["acessos"]} for d in serie_diaria],
        "ultimas_48h": ult48,
        "ultima_hora": ultima_hora,
        "media_por_hora_do_dia": media_hora,
        "detalhes_30d": detalhes,
        "campanhas_detalhe_30d": camp_detalhe,
        "origens_30d": resume_origens(origens, bool(refs_completo), vis_30d) if refs_completo is not None else None,
        "funis": {
            "desde": ini_funil_dt.astimezone(BRT).strftime("%Y-%m-%d"),
            "completo": funil_completo,
            "caminhos": funis([h for h in hits_funil if not h.get("event")], [h for h in hits_funil if h.get("event")]),
        } if funil_completo is not None else None,
        "eventos_desde": EVENTOS_DESDE,
    }

    # Bloco que falhou nesta coleta (429, rede) não vira zero nem lista vazia:
    # fica o valor da coleta anterior, e o JSON diz quais foram reaproveitados.
    anterior = {}
    try:
        if admin_privado.modo_privado():
            anterior = admin_privado.ler("stats") or {}
        else:
            anterior = json.loads((DATA_DIR / "stats.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — sem arquivo anterior, nada a reaproveitar
        pass
    reaproveitados = []
    for k, v in list(stats["detalhes_30d"].items()):
        if v is None:
            antigo = (anterior.get("detalhes_30d") or {}).get(k)
            stats["detalhes_30d"][k] = antigo if antigo is not None else []
            reaproveitados.append(k)
    for k in ("origens_30d", "funis", "campanhas_detalhe_30d"):
        if stats[k] is None:
            stats[k] = anterior.get(k)
            reaproveitados.append(k)
    stats["blocos_da_coleta_anterior"] = reaproveitados
    if reaproveitados:
        print(f"[aviso] blocos mantidos da coleta anterior: {', '.join(reaproveitados)}", file=sys.stderr)

    if admin_privado.modo_privado():
        admin_privado.gravar("stats", stats)
    else:
        write_json(DATA_DIR / "stats.json", stats)
        write_json(DOCS_DATA_DIR / "stats.json", stats)
    print(f"stats.json gravado: {pv_tudo} acessos all-time, {vis_tudo} visitantes, "
          f"{len(top)} páginas no Top, série de {len(serie_diaria)} dia(s).")


if __name__ == "__main__":
    main()
