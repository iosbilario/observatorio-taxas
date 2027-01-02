"""
render_index.py — Assa dados no HTML da landing (docs/index.html).

Lê docs/data/series.json + os history.json e injeta, entre marcadores no
index.html, blocos ESTÁTICOS (funcionam sem JavaScript):

  <!-- carimbo:inicio -->   data, hora da coleta e commit
  <!-- boletim:inicio -->   as perguntas do dia, com resposta, valor e direcionador
  <!-- divulgacoes:inicio --> últimas divulgações e próximas (agenda)
  <!-- novidades:inicio -->   páginas novas em destaque (Focus, resumo, Tesouro,
                              dados em CSV, índices do mês e do ano, perguntas)
  <!-- mais:inicio -->      indicadores por tema (scripts/catalogo_home.py)
  <!-- var:inicio -->       recibo do VAR (IPCA 2019-2022 vs 2023-hoje), com veredito
  <!-- rebobinar:inicio -->  fita de 6 meses + a manchete do mês atual

Também regenera a seção editorial /noticias/ e docs/sitemap.xml com todas as
páginas (topo + reajuste + correção). Notícias entra aqui porque monitor e
validate já chamam este script antes de sync_nav.py e do sitemap.

Roda DEPOIS do fetch no cron. O JS da página hidrata por cima (sparklines,
calculadora), mas todos os números aparecem no HTML cru. Idempotente, só stdlib.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from tempo_series import rotulo_card, vigencia_meta  # noqa: E402
from build_pages import aplica_fator  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "docs" / "data"
INDEX = ROOT / "docs" / "index.html"
SITEMAP = ROOT / "docs" / "sitemap.xml"
LASTMOD_STATE = ROOT / "data" / "sitemap_lastmod.json"
BASE_URL = "https://observatoriodetaxas.tec.br"
REPO_URL = "https://github.com/iosbilario/observatorio-taxas"

MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MESC = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
        "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]

# As perguntas do dia (ordem = ordem de exibição). Desemprego, salário
# mínimo e CDI fecham em trio na grade bento (16/12/2026).
BOLETIM = [
    {"cod": 432, "anchor": "selic", "pergunta": "Qual é a Selic hoje?", "rot": "Meta Selic", "suf": "% a.a.",
     "casas": 2, "link": "indicadores/meta-selic/", "link_txt": "Histórico da Selic"},
    {"cod": 13522, "anchor": "ipca", "pergunta": "Qual é a inflação acumulada em 12 meses?", "rot": "IPCA 12 meses",
     "suf": "%", "casas": 2, "link": "indicadores/ipca-12-meses/", "link_txt": "IPCA mês a mês"},
    {"cod": 1, "anchor": "dolar", "pergunta": "Quanto está o dólar hoje?", "rot": "Dólar (venda)", "pref": "R$ ",
     "casas": 4, "link": "indicadores/dolar/", "link_txt": "Histórico do dólar"},
    {"cod": 189, "anchor": "igpm", "pergunta": "Quanto vai subir o aluguel?", "rot": "IGP-M no mês", "suf": "%",
     "casas": 2, "link": "reajuste/igpm-{mes}/", "link_txt": "Calcular o meu reajuste"},
    {"cod": 24369, "anchor": "desemprego", "pergunta": "Qual é a taxa de desemprego?", "rot": "Desemprego",
     "suf": "%", "casas": 1, "link": "indicadores/desemprego/", "link_txt": "Série completa"},
    {"cod": 1619, "anchor": "salario-minimo", "pergunta": "Quanto está o salário mínimo?", "rot": "Salário mínimo",
     "pref": "R$ ", "casas": 2, "link": "indicadores/salario-minimo/", "link_txt": "Série completa"},
    {"cod": 4389, "anchor": "cdi", "pergunta": "Quanto está o CDI?", "rot": "CDI (taxa DI)",
     "suf": "% a.a.", "casas": 2, "link": "indicadores/cdi/", "link_txt": "Série completa"},
]

# Indicadores de nível para eleger a manchete do Rebobinar (z-score do movimento).
# Mesmo conjunto do rebobinar.html, para a manchete assada bater com a da página.
NIVEL = {432: "a Selic", 13522: "a inflação em 12 meses", 1: "o dólar",
         21619: "o euro", 24369: "o desemprego"}


# --------------------------------------------------------------------------- #
def parse_date(d: str) -> datetime:
    return datetime.strptime(d, "%d/%m/%Y")


def load_history(cod: int) -> list[dict]:
    p = DATA_DIR / f"{cod}_history.json"
    if not p.exists():
        return []
    pts = json.loads(p.read_text(encoding="utf-8"))
    out = []
    for x in pts:
        try:
            out.append({"dt": parse_date(x["data"]), "v": float(str(x["valor"]).replace(",", ".")), "data": x["data"]})
        except (ValueError, KeyError):
            continue
    out.sort(key=lambda p: p["dt"])
    return out


def fmt_num(v: float, dec: int = 2) -> str:
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mensal_ultimo(pts: list[dict]) -> list[tuple[str, float]]:
    """[(aaaa-mm, último valor do mês), ...] em ordem cronológica."""
    porm: dict[str, float] = {}
    for p in pts:
        porm[p["dt"].strftime("%Y-%m")] = p["v"]
    return sorted(porm.items())


def esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def git_sha() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                           capture_output=True, text=True, timeout=10)
        if r.returncode == 0:
            return r.stdout.strip()
    except Exception:
        pass
    return ""


DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo"]


def _meta_dt() -> datetime:
    meta = DATA_DIR / "meta.json"
    if meta.exists():
        try:
            iso = json.loads(meta.read_text(encoding="utf-8")).get("gerado_em", "")
            return datetime.fromisoformat(iso)
        except Exception:
            pass
    return datetime.now()


def hora_coleta() -> str:
    return _meta_dt().strftime("%H:%M")


def data_extenso() -> str:
    d = _meta_dt()
    return f"{cap(DIAS[d.weekday()])}, {d.day} de {MESC[d.month - 1]} de {d.year}"


# --------------------------------------------------------------------------- #
def _delta_partes(pts: list[dict], dec: int, pref: str, unidade_delta: str = " p.p.") -> tuple[str, str, str, str]:
    """Direcionador do mês em partes: (classe, seta, valor, base). Compara o
    último valor com o último do mês anterior. ▲ subiu, ▼ caiu, ■ igual.
    Sem base de comparação, seta e valor vêm vazios e a base carrega o
    aviso. As partes são o delta do contrato Stat (PR 6): seta, valor em
    destaque e a base ("no mês") em texto miúdo."""
    ml = mensal_ultimo(pts)
    if len(ml) < 2:
        return "flat", "", "", "sem base de comparação"
    d = pts[-1]["v"] - ml[-2][1]
    if abs(d) < 0.5 * 10 ** -dec:
        d = 0.0
    cls = "up" if d > 0 else "down" if d < 0 else "flat"
    seta = "▲" if cls == "up" else "▼" if cls == "down" else "■"
    unidade = ("R$ " + fmt_num(abs(d), dec)) if pref == "R$ " else (fmt_num(abs(d), dec) + unidade_delta)
    valor = f'{"+" if d > 0 else "-" if d < 0 else ""}{unidade}'
    return cls, seta, valor, "no mês"


def _delta(pts: list[dict], dec: int, pref: str, unidade_delta: str = " p.p.") -> tuple[str, str]:
    """Direcionador do mês: (classe, texto), a composição de _delta_partes."""
    cls, seta, valor, base = _delta_partes(pts, dec, pref, unidade_delta)
    return cls, (f"{seta} {valor} {base}" if seta else base)


def _mes(dt: datetime) -> str:
    return f"{MESC[dt.month - 1]} de {dt.year}"


def versao_dados() -> dict | None:
    """docs/data/versao.json: o commit que gravou os dados servidos pelo site
    (scripts/versao_dados.py, rodado pelo monitor depois da coleta)."""
    p = DATA_DIR / "versao.json"
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    sha = str(v.get("sha", ""))
    return v if re.fullmatch(r"[0-9a-f]{40}", sha) else None


def bloco_carimbo() -> str:
    """Linha acima do título: quando os dados foram publicados, o commit dos
    dados e o link para o que mudou nessa coleta.

    A hora é a da coleta que publicou dados novos (meta.json só muda quando
    algum dado muda). As datas de referência de cada série ficam nos cards,
    separadas desta. O hash é o do commit que gravou os dados exibidos
    (versao.json), não o do commit que publicou o HTML."""
    hora, v = hora_coleta(), versao_dados()
    return (f'<p class="carimbo-linha"><span id="hoje">{esc(data_extenso())}</span> · dados publicados às {esc(hora)} · '
            + (f'commit <a href="{REPO_URL}/commit/{v["sha"]}">{esc(v["curto"])}</a> · ' if v else "")
            + '<a href="mudancas/">o que mudou nesta coleta?</a> · fonte SGS/BACEN</p>')


def _frase(b: dict, pts: list[dict]) -> str:
    """Resposta em uma frase, montada com os números da série."""
    cur, ref = pts[-1]["v"], pts[-1]["dt"]
    v = fmt_num(cur, b["casas"])
    if b["cod"] == 432:
        desde, antes = vigencia_meta(pts)
        txt = f"A Meta Selic definida pelo Copom é de <strong>{v}% ao ano</strong>, em vigor desde {desde.strftime('%d/%m/%Y')}"
        if antes is not None:
            txt += f", quando passou de {fmt_num(antes, 2)}% para {v}%"
        return txt + f". Última observação na série 432 do Banco Central: {ref.strftime('%d/%m/%Y')}."
    if b["cod"] == 13522:
        return (f"O IPCA acumulou <strong>{v}%</strong> nos 12 meses até {_mes(ref)}, pela série 13522 do Banco Central. "
                "O índice é do IBGE.")
    if b["cod"] == 1:
        return (f"O dólar PTAX de venda ficou em <strong>R$ {v}</strong> na cotação de {ref.strftime('%d/%m/%Y')}. "
                "É a taxa de referência do Banco Central, calculada todo dia útil.")
    if b["cod"] == 189:
        fator = 1.0
        for p in pts[-12:]:
            fator *= 1 + p["v"] / 100
        ac = (fator - 1) * 100
        return (f"O IGP-M variou <strong>{v}%</strong> em {_mes(ref)} e acumula {fmt_num(ac, 2)}% em 12 meses. "
                f"Um aluguel de R$ 2.000,00 reajustado por ele vai a R$ {fmt_num(aplica_fator(2000, fator), 2)}.")
    if b["cod"] == 24369:
        return (f"A desocupação ficou em <strong>{v}%</strong> no trimestre móvel até {_mes(ref)}, "
                "segundo a PNAD Contínua do IBGE.")
    if b["cod"] == 1619:
        return (f"O salário mínimo está em <strong>R$ {v}</strong> na competência de {_mes(ref)}, "
                "pela série 1619 do Banco Central.")
    if b["cod"] == 4389:
        return (f"O CDI ficou em <strong>{v}% ao ano</strong> na taxa de {ref.strftime('%d/%m/%Y')}, "
                "pela série 4389 do Banco Central. É a referência da renda fixa.")
    return f"<strong>{v}</strong>"


def bloco_boletim() -> str:
    """As perguntas do dia: pergunta, resposta em uma frase, valor,
    direcionador do mês, data de referência e minigráfico."""
    itens = []
    for b in BOLETIM:
        pts = load_history(b["cod"])
        if not pts:
            continue
        pref, suf, dec = b.get("pref", ""), b.get("suf", ""), b["casas"]
        cls, d_seta, d_valor, d_base = _delta_partes(pts, dec, pref)
        if d_seta:
            delta_html = (f'<p class="stat-delta {cls}"><span class="stat-seta" aria-hidden="true">{d_seta}</span> '
                          f'<strong>{esc(d_valor)}</strong> '
                          f'<span class="stat-delta-base">{esc(d_base)}</span></p>')
        else:
            delta_html = (f'<p class="stat-delta {cls}">'
                          f'<span class="stat-delta-base">{esc(d_base)}</span></p>')
        ref = pts[-1]["dt"]
        link = b["link"].replace("{mes}", f"{MESC[ref.month - 1]}-{ref.year}")
        itens.append(
            f'<article class="resp" id="{b["anchor"]}">'
            f'<div class="resp-texto"><h2>{esc(b["pergunta"])}</h2>'
            f'<p>{_frase(b, pts)} <a class="resp-link" href="{link}">{esc(b["link_txt"])} →</a></p></div>'
            # O número no contrato da família Stat do Refy (PR 6): rótulo,
            # valor com unidade, delta em partes e a referência como
            # descrição — o mesmo dialeto de classes do PR #306 nas séries
            # (stat-rotulo, stat-valor, stat-unidade, stat-delta, stat-seta,
            # stat-delta-base, stat-desc), com o estilo da home na folha
            # dela. A classe de direção (up/down/flat) fica no delta: a
            # família prevê cor semântica no delta e a home já tinha as
            # cores medidas do cartão da Selic (PR #195).
            f'<div class="resp-lado stat"><span class="stat-rotulo">{esc(b["rot"])}</span>'
            f'<p class="stat-valor"><strong>{esc(pref + fmt_num(pts[-1]["v"], dec))}</strong>'
            + (f'<span class="stat-unidade">{esc(suf)}</span>' if suf else "")
            + f'</p>{delta_html}'
            f'<p class="stat-desc">{esc(rotulo_card(b["cod"], pts))}</p>'
            f'<div class="spark" data-cod="{b["cod"]}" data-casas="{dec}" aria-hidden="true"></div></div>'
            f'</article>'
        )
    return '<div class="respostas">\n' + "\n".join(itens) + "\n</div>"


def bloco_mais() -> str:
    """Indicadores por tema (scripts/catalogo_home.py): as séries com ficha em
    /indicadores/, agrupadas por tema, com valor, referência, variação e
    minigráfico. O marcador continua "mais" (era a grade "Mais indicadores")."""
    import catalogo_home
    return catalogo_home.gerar()


def acumulado(pts: list[dict], a: str, z: str) -> tuple[float, int]:
    """Acumulado composto das variações mensais entre aaaa-mm a e z (inclusive)."""
    fator, n = 1.0, 0
    for p in pts:
        ym = p["dt"].strftime("%Y-%m")
        if a <= ym <= z:
            fator *= 1 + p["v"] / 100.0
            n += 1
    return (fator - 1.0) * 100.0, n


MESES_EXEMPLO_VAR = 48   # duração de cada período no recibo de exemplo da capa


def bloco_var() -> str:
    pts = load_history(433)  # IPCA variação mensal
    if not pts:
        return ""
    # Dois períodos seguidos de mesma duração, o segundo terminando no último
    # mês com dado (o mesmo default do VAR: var-nucleo.js, intervaloComparavel).
    ult = pts[-1]["dt"].strftime("%Y-%m")
    n = MESES_EXEMPLO_VAR
    b2n = _ym_num(ult)
    a1, a2, b1, b2 = _ym_from(b2n - 2 * n + 1), _ym_from(b2n - n), _ym_from(b2n - n + 1), ult
    ac_a, obs_a = acumulado(pts, a1, a2)
    ac_b, obs_b = acumulado(pts, b1, b2)
    conf = ac_a > ac_b
    vered = "CONFERE" if conf else "NÃO CONFERE"
    vcls = "ok" if conf else "no"

    def rot(ym):
        y, m = ym.split("-")
        return f"{MES[int(m) - 1]}/{y}"

    claim = (f"O IPCA acumulado entre {rot(a1)} e {rot(a2)} foi maior "
             f"do que entre {rot(b1)} e {rot(b2)}.")
    v = versao_dados()
    perma = (f"var.html?s=433&amp;op=acum&amp;a1={a1}&amp;a2={a2}&amp;b1={b1}&amp;b2={b2}&amp;cmp=maior"
             + (f"&amp;sha={v['sha']}" if v else ""))

    def dur(obs):
        return f"{n} meses" + (f", {obs} com dado" if obs != n else "")

    return (
        '<div class="recibo-mini">'
        '<p class="rc-h">RECIBO · VAR DA ECONOMIA</p>'
        f'<p class="rc-claim">{esc(claim)}</p>'
        f'<div class="rc-row"><span>{esc(rot(a1))} a {esc(rot(a2))} · {esc(dur(obs_a))}</span><strong>{fmt_num(ac_a)}%</strong></div>'
        f'<div class="rc-row"><span>{esc(rot(b1))} a {esc(rot(b2))} · {esc(dur(obs_b))}</span><strong>{fmt_num(ac_b)}%</strong></div>'
        f'<p class="rc-vered {vcls}">{vered}</p>'
        + (f'<p class="rc-h">dados do commit {esc(v["curto"])}</p>' if v else "")
        + '</div>'
        f'<a class="btn-link" href="{perma}">Abrir e auditar este recibo no VAR →</a>'
    )


def _ym_num(ym: str) -> int:
    y, m = ym.split("-"); return int(y) * 12 + int(m) - 1


def _ym_from(n: int) -> str:
    return f"{n // 12}-{n % 12 + 1:02d}"


def _asof(ml: list[tuple[str, float]], alvo: str):
    """Valor as-of fim do mês alvo (carrega o último conhecido; None se não há)."""
    val = None
    for ym, v in ml:
        if ym <= alvo:
            val = v
        else:
            break
    return val


def bloco_rebobinar() -> str:
    series_ml = {}
    ultimo_mes = ""
    for cod in NIVEL:
        ml = mensal_ultimo(load_history(cod))
        if len(ml) >= 3:
            series_ml[cod] = ml
            ultimo_mes = max(ultimo_mes, ml[-1][0])
    if not series_ml:
        return ""

    prev_mes = _ym_from(_ym_num(ultimo_mes) - 1)
    # Manchete: maior |z| no MESMO mês de referência (as-of, com carry-forward).
    # Série defasada tem delta 0 no mês corrente e não vira manchete.
    melhor = None  # (absz, cod, delta)
    for cod, ml in series_ml.items():
        # Desvio sobre os ~24 meses recentes (mesma janela do rebobinar.html),
        # senão a volatilidade de 2015+ encolhe o z e some com a manchete.
        ml_rec = ml[-25:]
        vals = [v for _, v in ml_rec]
        deltas = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
        if not deltas:
            continue
        mean = sum(deltas) / len(deltas)
        std = math.sqrt(sum((d - mean) ** 2 for d in deltas) / len(deltas))
        cur, prv = _asof(ml, ultimo_mes), _asof(ml, prev_mes)
        if cur is None or prv is None:
            continue
        dlast = cur - prv
        z = 0.0 if std < 1e-9 else dlast / std
        if melhor is None or abs(z) > melhor[0]:
            melhor = (abs(z), cod, dlast)
    if melhor is None:
        return ""

    _, cod, dlast = melhor
    ind = NIVEL[cod]
    y, m = ultimo_mes.split("-")
    # O mês entra em minúscula e só a primeira letra da manchete sobe
    # ("ditou o rumo de dezembro de 2026", mas "Dezembro de 2026: ...").
    mes_txt = f"{MESC[int(m) - 1]} de {y}"
    quieto = melhor[0] < 0.4
    direc = "flat" if quieto else ("up" if dlast > 1e-9 else "down" if dlast < -1e-9 else "flat")
    # Templates (sorteio determinístico pelo mês). Sem travessão, sem "ciclo",
    # e sem "de {ind}" (evita a contração "de o"/"de a").
    TPL = {
        "up": ["{mes}: {ind} rouba a cena", "{Ind} não deu trégua em {mes}", "{Ind} ditou o rumo de {mes}"],
        "down": ["{Ind} finalmente cede", "{mes}: {ind} perde força", "{Ind} recuou e marcou {mes}"],
        "flat": ["{mes}: um mês de poucas surpresas", "Poucos números se mexeram em {mes}"],
    }
    lst = TPL[direc]
    h = 2166136261
    for ch in ultimo_mes:
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    tpl = lst[h % len(lst)]
    manch = cap(tpl.replace("{mes}", mes_txt).replace("{Ind}", cap(ind)).replace("{ind}", ind))

    # Fita: os 6 meses de calendário terminando no mês de referência.
    base = _ym_num(ultimo_mes)
    meses6 = [_ym_from(base - i) for i in range(5, -1, -1)]
    nos = "".join(
        f'<span class="no-mini{" ativo" if i == len(meses6) - 1 else ""}"></span>'
        for i in range(len(meses6))
    )
    r0 = meses6[0].split("-"); r1 = meses6[-1].split("-")
    faixa = f"{MES[int(r0[1]) - 1]}/{r0[0][2:]} … {MES[int(r1[1]) - 1]}/{r1[0][2:]}"

    return (
        f'<div class="fita-mini" aria-hidden="true"><span class="fio-mini"></span>{nos}</div>'
        f'<p class="fita-meses">{esc(faixa)}</p>'
        f'<p class="manchete-mes">{esc(manch)}</p>'
        f'<a class="btn-link" href="rebobinar.html">Rebobinar mês a mês →</a>'
    )


# --------------------------------------------------------------------------- #
def bloco_divulgacoes(n: int = 3) -> str:
    """Últimas divulgações (data/publicacoes.json, scripts/build_divulgacoes.py)
    e o link do RSS. Mesma ordem do feed: registro mais recente primeiro."""
    try:
        pubs = json.loads((ROOT / "data" / "publicacoes.json").read_text(encoding="utf-8")).get("publicacoes", [])
    except (OSError, ValueError):
        pubs = []
    pubs = sorted(pubs, key=lambda p: (p["registrado_em"], p["competencia"], p["revisao"], p["id"]), reverse=True)[:n]
    import build_divulgacoes as D     # aqui: evita carregar os geradores quando o bloco não é usado
    cards = []
    for p in pubs:
        lt = p["leitura"]
        t = D.titulo(p)
        cards.append(f'<a class="guia-card" href="{p["url"].replace(BASE_URL + "/", "")}">'
                     f'<span class="rot">{esc(D.SERIES[p["serie"]]["nome"])} · {esc(D.periodo(lt))}</span>'
                     f'<h3>{esc(t)}</h3><p>{esc(lt["frases"][0] if lt["frases"] else "")}</p></a>')
    vazio = "" if cards else '<p class="sub">Nenhuma divulgação registrada ainda.</p>'
    return (f'{vazio}<div class="guias-grade">{"".join(cards)}</div>'
            '<p class="sub" style="margin-top:1rem"><a href="feed.xml">Assinar o RSS das divulgações</a></p>')


def bloco_novidades() -> str:
    """Páginas novas em destaque na home, para quem volta ao site enxergar o
    que entrou. O cartão de período aponta para o mês fechado mais recente
    (competência do IPCA) e para o ano corrente, andando sozinho a cada
    coleta. Mesmos cartões dos guias, sem estilo novo."""
    pts = load_history(433)
    ref = pts[-1]["dt"] if pts else _meta_dt()
    mes = f"{MESC[ref.month - 1]} de {ref.year}"
    cards = [
        ("noticias/lci-lca-imposto-de-renda-5-por-cento/", "Notícias", "LCI e LCA novas vão pagar Imposto de Renda?",
         "O que continua isento, a conta do rendimento líquido e o que ainda falta para a regra virar lei."),
        ("focus/", "Projeções do mercado", "Boletim Focus",
         "O que as instituições consultadas pelo Banco Central projetam para IPCA, Selic, PIB e dólar, com a mediana de cada ano."),
        ("resumo-do-mes/", "Fechamento do mês", "Resumo do mês",
         "Os números do mês fechado numa página só, com texto pronto para copiar e imagem para compartilhar."),
        ("tesouro-direto/", "Títulos públicos", "Tesouro Direto",
         "Taxas e preços de compra e venda dos títulos do dia, direto do arquivo oficial do Tesouro Transparente."),
        (f"indicadores/{MESC[ref.month - 1]}-{ref.year}/", "Mês e ano fechados", f"Índices de {mes}",
         f"Os números fechados de {mes} lado a lado, e os do ano em curso, com a fonte de cada linha."),
        ("quanto-rende-a-poupanca/", "Conta aberta", "Quanto rende a poupança?",
         "A conta com a taxa de hoje e a fórmula à vista. Tem também CDI, Tesouro Selic, juro real, Selic hoje, IPCA acumulado, dólar e salário mínimo."),
    ]
    itens = "".join(
        f'<a class="guia-card" href="{href}"><span class="rot">{esc(rot)}</span>'
        f'<h3>{esc(titulo)}</h3><p>{esc(texto)}</p></a>'
        for href, rot, titulo, texto in cards)
    return f'<div class="guias-grade">{itens}</div>'


def bloco_agenda() -> str:
    """Próximas divulgações (build_calendario.py), ao lado das últimas."""
    import build_calendario as K
    evs, _, hoje, _, _ = K.carregar()
    return K.bloco_proximos(evs, hoje)


def inject(html: str, nome: str, conteudo: str) -> str:
    pat = re.compile(rf"(<!-- {nome}:inicio -->).*?(<!-- {nome}:fim -->)", re.S)
    if not pat.search(html):
        raise SystemExit(f"marcador '{nome}' não encontrado em index.html")
    return pat.sub(lambda m: m.group(1) + "\n" + conteudo + "\n" + m.group(2), html)


def _hoje_brt() -> str:
    """Data de hoje em Brasília (o cron roda em UTC; o site fala em BRT)."""
    return datetime.now(timezone(timedelta(hours=-3))).strftime("%Y-%m-%d")


# Partes do HTML que mudam sem mudar o conteúdo (o hash do commit no carimbo
# do boletim muda a cada commit do robô, mesmo sem dado novo).
_RUIDO = [re.compile(r'commit <a href="[^"]*">[0-9a-f]{6,40}</a>'),
          re.compile(r'(?:&amp;|&)sha=[0-9a-f]{40}'),
          re.compile(r'dados do commit [0-9a-f]{7}</p>')]

# Versão de asset para cache-busting (arquivo.css?v=<hash>, arquivo.js?v=<hash>):
# trocar o hash do asset não muda o conteúdo da página. Sem normalizar, uma
# troca de ?v= replicada (ex.: demonstrativo.js em 537 páginas) marca todas
# como alteradas no lastmod e no IndexNow. Mantém o "?v=" e apaga só o valor.
_VERSAO_ASSET = re.compile(r"(\.[a-z0-9]+\?v=)[0-9a-f]+")


def impressao_digital(arquivo: Path) -> str:
    """Impressão digital de um arquivo de docs/ (ver impressao_digital_html)."""
    return impressao_digital_html(arquivo.read_text(encoding="utf-8"))


def impressao_digital_html(html: str) -> str:
    """Hash do que importa para quem lê a página: <title>, meta description e
    o conteúdo principal. Fica de fora o que não é conteúdo (CSS, CSP, header
    replicado, beacon), para que o lastmod só mude quando a página muda.
    O rodapé replicado de partials/rodape.html também fica de fora, assim
    como o valor do ?v= de cache-busting dos assets (ver _VERSAO_ASSET).
    Também usada por indexnow.py para conferir, no site publicado, que a
    versão no ar é a mesma do estado (deploy confirmado).

    Conteúdo principal = trecho entre <!-- conteudo:inicio --> e
    <!-- conteudo:fim --> quando existe (páginas de mês: o bloco de navegação
    "últimos 12 meses", que muda em TODAS as páginas do índice a cada mês
    novo, fica fora dele e não conta como mudança da página); senão, o
    <body> sem header replicado, scripts e estilos."""
    partes = []
    for pat in (r"<title>.*?</title>", r'<meta name="description"[^>]*>'):
        m = re.search(pat, html, re.S)
        partes.append(m.group(0) if m else "")
    corpo = re.search(r"<!-- conteudo:inicio -->.*?<!-- conteudo:fim -->", html, re.S)
    if corpo:
        partes.append(corpo.group(0))
    else:
        # Sem marcadores: o <body> inteiro menos header replicado, scripts e
        # estilos. (Na landing o boletim do dia fica FORA do <main>.)
        m = re.search(r"<body\b.*</body>", html, re.S)
        b = m.group(0) if m else html
        b = re.sub(r"<!-- nav:start -->.*?<!-- nav:end -->", "", b, flags=re.S)
        b = re.sub(r"<!-- rodape:start -->.*?<!-- rodape:end -->\n?", "", b, flags=re.S)
        b = re.sub(r"<(script|style)\b.*?</\1>", "", b, flags=re.S)
        partes.append(b)
    texto = "\n".join(partes)
    for r in _RUIDO:
        texto = r.sub("", texto)
    texto = _VERSAO_ASSET.sub(r"\1", texto)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def _data_git(arquivo: Path) -> str | None:
    """Data do último commit do arquivo, SE o arquivo não mudou desde então.
    Só usada para semear o estado na primeira execução."""
    try:
        rel = arquivo.relative_to(ROOT).as_posix()
        limpo = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=ROOT,
                               capture_output=True, timeout=10).returncode == 0
        if not limpo:
            return None
        r = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=ROOT,
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip() or None
    except Exception:
        return None


def _arquivo_da_url(url: str) -> Path:
    caminho = url[len(BASE_URL) + 1:]
    return ROOT / "docs" / (caminho + "index.html" if caminho.endswith("/") or caminho == "" else caminho)


def rebuild_sitemap() -> int:
    """Único escritor de docs/sitemap.xml.

    lastmod por URL = última data em que a impressão digital do conteúdo
    mudou, guardada em data/sitemap_lastmod.json (versionado junto com os
    dados). Antes, todas as URLs recebiam a data do dia a cada coleta, o que
    tornava o lastmod inútil para os buscadores e gerava commit diário.
    """
    hoje = _hoje_brt()
    docs = ROOT / "docs"
    # O Radar está fora: as páginas existem em docs/radar/, mas não são
    # divulgadas enquanto o coletor não estiver no ar.
    urls = [f"{BASE_URL}/", f"{BASE_URL}/rebobinar.html",
            f"{BASE_URL}/var.html",
            f"{BASE_URL}/reajuste/", f"{BASE_URL}/correcao/", f"{BASE_URL}/apoie/", f"{BASE_URL}/sobre/", f"{BASE_URL}/acessibilidade/", f"{BASE_URL}/selos/", f"{BASE_URL}/imprensa/", f"{BASE_URL}/links/", f"{BASE_URL}/privacidade/", f"{BASE_URL}/termos/", f"{BASE_URL}/mcp/", f"{BASE_URL}/indicadores/", f"{BASE_URL}/tesouro-direto/", f"{BASE_URL}/resumo-do-mes/", f"{BASE_URL}/focus/", f"{BASE_URL}/dados/", f"{BASE_URL}/api/", f"{BASE_URL}/comparador/", f"{BASE_URL}/simulador-cdi/", f"{BASE_URL}/calculadoras/", f"{BASE_URL}/comparador-renda-fixa/", f"{BASE_URL}/darf-em-atraso/", f"{BASE_URL}/preco-medio/", f"{BASE_URL}/emprestimos-e-financiamentos/", f"{BASE_URL}/ipca-e/", f"{BASE_URL}/poupanca-mes-a-mes/", f"{BASE_URL}/taxas-de-juros/", f"{BASE_URL}/combustiveis/", f"{BASE_URL}/ptax-por-data/", f"{BASE_URL}/quanto-rende-a-poupanca/", f"{BASE_URL}/quanto-rende-o-cdi/", f"{BASE_URL}/em-quanto-tempo-o-dinheiro-dobra/", f"{BASE_URL}/juro-real-hoje/", f"{BASE_URL}/quanto-rende-o-tesouro-selic/", f"{BASE_URL}/qual-a-selic-hoje/", f"{BASE_URL}/qual-o-ipca-acumulado/", f"{BASE_URL}/quanto-vale-o-dolar-hoje/", f"{BASE_URL}/qual-o-salario-minimo-hoje/", f"{BASE_URL}/copom/", f"{BASE_URL}/quanto-custa-o-credito/", f"{BASE_URL}/correcao-monetaria-com-multa-e-juros/", f"{BASE_URL}/guias/", f"{BASE_URL}/noticias/", f"{BASE_URL}/mudancas/", f"{BASE_URL}/divulgacoes/", f"{BASE_URL}/calendario/"]
    # Portas históricas do Rebobinar: uma página por ano e série.
    for padrao in ("quanto-era-a-selic-em-*", "quanto-valia-o-dolar-em-*",
                   "qual-foi-o-ipca-em-*", "quanto-era-o-salario-minimo-em-*"):
        for idx in sorted(docs.glob(padrao + "/index.html")):
            urls.append(f"{BASE_URL}/{idx.parent.name}/")
    for sub in ("reajuste", "correcao", "indicadores", "guias", "noticias"):
        for idx in sorted((docs / sub).glob("*/index.html")):
            urls.append(f"{BASE_URL}/{sub}/{idx.parent.name}/")
    # Páginas do arquivo de notícias (/noticias/pagina/N/): ficam um
    # nível abaixo do glob de um nível só acima, então entram à parte.
    for idx in sorted((docs / "noticias" / "pagina").glob("*/index.html")):
        urls.append(f"{BASE_URL}/noticias/pagina/{idx.parent.name}/")
    for idx in sorted((docs / "calendario").glob("*/index.html")):
        urls.append(f"{BASE_URL}/calendario/{idx.parent.name}/")
    if (docs / "ptax" / "index.html").is_file():
        urls.append(f"{BASE_URL}/ptax/")
        for idx in sorted((docs / "ptax").glob("*/index.html")):
            urls.append(f"{BASE_URL}/ptax/{idx.parent.name}/")
    if (docs / "taxas-de-juros" / "index.html").is_file():
        for idx in sorted((docs / "taxas-de-juros").glob("*/index.html")):
            urls.append(f"{BASE_URL}/taxas-de-juros/{idx.parent.name}/")
    if (docs / "combustiveis" / "index.html").is_file():
        for idx in sorted((docs / "combustiveis").glob("*/index.html")):
            urls.append(f"{BASE_URL}/combustiveis/{idx.parent.name}/")
    # Edições arquivadas do ICE-UF (/combustiveis/indice/<mes>/): um nível
    # abaixo do glob de um nível só acima, como as páginas do arquivo de
    # notícias, então entram à parte.
    if (docs / "combustiveis" / "indice" / "index.html").is_file():
        for idx in sorted((docs / "combustiveis" / "indice").glob("*/index.html")):
            urls.append(f"{BASE_URL}/combustiveis/indice/{idx.parent.name}/")
    for idx in sorted((docs / "divulgacoes").glob("*/*/**/index.html")):
        urls.append(f"{BASE_URL}/{idx.parent.relative_to(docs).as_posix()}/")
    # Núcleo em inglês (docs/en/): todas as páginas geradas por build_en.py.
    for idx in sorted((docs / "en").rglob("index.html")):
        rel = idx.parent.relative_to(docs).as_posix()
        urls.append(f"{BASE_URL}/{rel}/")
    vistos, unicas = set(), []
    for u in urls:
        if u not in vistos and _arquivo_da_url(u).is_file():
            vistos.add(u); unicas.append(u)

    estado: dict = {}
    if LASTMOD_STATE.exists():
        try:
            estado = json.loads(LASTMOD_STATE.read_text(encoding="utf-8"))
        except ValueError:
            estado = {}
    semear = not estado
    novo: dict = {}
    for u in unicas:
        arq = _arquivo_da_url(u)
        h = impressao_digital(arq)
        ant = estado.get(u)
        if ant and ant.get("hash") == h:
            novo[u] = ant
        else:
            data = (_data_git(arq) if semear else None) or hoje
            novo[u] = {"hash": h, "lastmod": data}

    texto_estado = json.dumps(novo, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if not LASTMOD_STATE.exists() or LASTMOD_STATE.read_text(encoding="utf-8") != texto_estado:
        LASTMOD_STATE.write_text(texto_estado, encoding="utf-8")

    body = "".join(
        # loc percent-encoded (protocolo de sitemaps exige URL escapada; as
        # páginas de "março" têm "ç" no caminho). É a MESMA URL, só escapada.
        f"  <url><loc>{quote(u, safe=':/')}</loc><lastmod>{novo[u]['lastmod']}</lastmod></url>\n"
        for u in unicas
    )
    SITEMAP.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n",
        encoding="utf-8",
    )
    return len(unicas)


def _cartao_noticia_home(a: dict) -> str:
    texto = f'<span class="rot">Notícias</span><h3>{a["h1"]}</h3><p>{a["resumo"]}</p>'
    foto = build_noticias_miniatura(a)
    if foto:
        return (f'<a class="guia-card noticia-com-foto" href="noticias/{a["slug"]}/">{foto}'
                f'<span class="noticia-texto">{texto}</span></a>')
    return f'<a class="guia-card" href="noticias/{a["slug"]}/">{texto}</a>'


def build_noticias_miniatura(a: dict) -> str:
    import build_noticias
    return build_noticias.miniatura(a, f'noticias/{a["slug"]}/')


def bloco_noticias_home() -> str:
    """Últimas notícias na home, acima do catálogo de indicadores.

    A mais recente com foto vira o destaque aprovado por Leandro em
    17/12/2026: cartão de vidro sobre a foto, com kicker, título e resumo.
    As seguintes seguem nos cartões atuais, com miniatura discreta. Se a
    mais recente não tiver foto, o bloco inteiro volta ao formato atual.
    """
    import build_noticias
    recentes = build_noticias.ARTIGOS[:3]
    if not recentes or not recentes[0].get("imagem"):
        cards = [_cartao_noticia_home(a) for a in recentes]
        return '<div class="guias-grade">' + "".join(cards) + "</div>"

    a = recentes[0]
    # No destaque o percentual vai em símbolo, como na chamada aprovada.
    titulo = re.sub(r"(\d+(?:,\d+)?) por cento", r"\1%", a["h1"])
    resumo = re.sub(r"(\d+(?:,\d+)?) por cento", r"\1%", a["resumo"])
    credito = a.get("imagem_credito", "")
    rotulo = "Ilustração de" if a.get("imagem_tipo") == "ilustracao" else "Foto de"
    credito_html = (f'<span class="noticia-destaque-credito">{rotulo} {esc(credito)}</span>'
                    if credito else "")
    destaque = (
        f'<a class="noticia-destaque" href="noticias/{a["slug"]}/">'
        f'<img class="noticia-destaque-foto" src="noticias/{a["slug"]}/{a["imagem"]}" '
        f'width="{a["imagem_largura"]}" height="{a["imagem_altura"]}" '
        f'alt="{esc(a["imagem_alt"])}" loading="lazy" decoding="async"/>'
        '<span class="noticia-destaque-vidro">'
        '<span class="noticia-destaque-kicker">Notícias</span>'
        f'<h3>{esc(titulo)}</h3><p>{esc(resumo)}</p>{credito_html}'
        '</span></a>')
    cards = [_cartao_noticia_home(x) for x in recentes[1:]]
    return ('<div class="noticias-home">' + destaque +
            '<div class="guias-grade">' + "".join(cards) + "</div></div>")


def main() -> None:
    html = INDEX.read_text(encoding="utf-8")
    html = inject(html, "carimbo", bloco_carimbo())
    html = inject(html, "boletim", bloco_boletim())
    html = inject(html, "mais", bloco_mais())
    html = inject(html, "divulgacoes", bloco_divulgacoes())
    html = inject(html, "novidades", bloco_novidades())
    html = inject(html, "noticias-home", bloco_noticias_home())
    html = inject(html, "agenda", bloco_agenda())
    html = inject(html, "var", bloco_var())
    html = inject(html, "rebobinar", bloco_rebobinar())
    INDEX.write_text(html, encoding="utf-8")
    # Notícias: textos editoriais estáticos, regenerados antes do sitemap e
    # do sync_nav.py dos workflows, para menu e rodapé entrarem nas páginas.
    import build_noticias
    build_noticias.main()
    # Núcleo em inglês: regenera docs/en/ dos mesmos dados antes do sitemap,
    # para as URLs EN entrarem nele na mesma passada.
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_en
    build_en.main()
    n = rebuild_sitemap()
    print(f"index.html: carimbo + perguntas + mais indicadores + VAR + rebobinar assados. sitemap.xml: {n} URLs.")


if __name__ == "__main__":
    main()
