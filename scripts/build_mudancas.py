#!/usr/bin/env python3
"""
build_mudancas.py — Página estática /mudancas/: "O que mudou nesta coleta?".

Lê data/mudancas.json, que o fetch.py grava a cada coleta que publica dados
(no máximo as últimas 30), e mostra a mais recente separando:

  - revisões: data que já estava publicada e mudou de valor (o SGS reescreveu);
  - observações novas: data que ainda não existia.

Cada linha traz indicador, referência (competência, cotação etc., por
tempo_series.py), valor anterior e novo, e o link para o diff do arquivo no
commit da coleta. O navegador não consulta o histórico do Git: tudo o que a
página mostra está no HTML. O único pedido opcional é a hora da última
verificação (execução do monitor no GitHub Actions), feito por mudancas.js;
sem ele a página continua completa.

Sem mudancas.json (primeira publicação, antes de qualquer coleta registrada)
a página diz que ainda não há base anterior para comparar.

O menu e o rodapé entram por sync_nav.py; o sitemap, por render_index.py.

    python scripts/build_mudancas.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_ferramentas import CSP, e, head  # noqa: E402
from build_indicadores import variacao as variacao_serie  # noqa: E402
from build_pages import jsonld_script, migalhas  # noqa: E402
from tempo_series import classificar, explicacao_tipo, referencia, rotulo_tipo  # noqa: E402

DOCS = ROOT / "docs"
SAIDA = DOCS / "mudancas" / "index.html"
FONTE = ROOT / "data" / "mudancas.json"
VERSAO = DOCS / "data" / "versao.json"
BASE_URL = "https://observatoriodetaxas.tec.br"
URL = f"{BASE_URL}/mudancas/"
REPO = "iosbilario/observatorio-taxas"
REPO_URL = f"https://github.com/{REPO}"
CSP_PAGINA = CSP.replace("connect-src 'self'", "connect-src 'self' https://api.github.com")

CSS_PAGINA = """
.tabela-rolagem{overflow-x:auto;margin:.4rem 0 1rem}
.tabela-rolagem:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.tabela-rolagem table{min-width:520px}
.estado{border-left:3px solid var(--carimbo);padding:.2rem 0 .2rem .9rem;margin:1rem 0}
.estado p{margin:.3rem 0}
.coletas li{margin:.35rem 0}
/* EventTimeline do Refy (Mapa 2, item 3): histórico de atividade agrupado
   por data, com autor (a coleta), hora, conteúdo e ação (o diff no
   GitHub). O trilho é a borda dos eventos, com o ponto de cada evento. */
.lt-data{font-size:1rem;margin:1rem 0 .4rem}
.lt-eventos{list-style:none;margin:0 0 1rem;padding:0 0 0 1.1rem;border-left:2px solid var(--linha)}
.lt-evento{position:relative;padding:.35rem 0 .55rem}
.lt-evento::before{content:"";position:absolute;left:calc(-1.1rem - 5px);top:.62rem;width:8px;height:8px;border-radius:50%;background:var(--carimbo)}
.lt-meta{margin:0;font-size:.82rem;color:var(--papel-45)}
.lt-autor{font-family:"IBM Plex Mono",monospace;font-size:.68rem;letter-spacing:.08em;text-transform:uppercase;color:var(--papel-70)}
.lt-conteudo{margin:.15rem 0}
.lt-acao{margin:.1rem 0;font-size:.9rem}
.vazio{border:1px solid var(--linha);border-radius:10px;padding:1rem 1.1rem;margin:1rem 0}
.vazio-titulo{margin:0;font-weight:700}
.vazio-msg{margin:.3rem 0 0}
"""


def le(p: Path, padrao):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def valor(v) -> str:
    try:
        x = float(str(v).replace(",", "."))
    except ValueError:
        return str(v)
    return f"{x:.4f}".rstrip("0").rstrip(".").replace(".", ",")


def quando(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    return d.strftime("%d/%m/%Y às %H:%M") + " (horário de Brasília)"


def link_diff(coleta: dict, codigo) -> str:
    """Diff do arquivo da série no commit da coleta. Antes de o commit existir
    (o versao_dados.py o preenche no mesmo job), o histórico do arquivo."""
    arq = f"data/{codigo}_history.json"
    if coleta.get("commit"):
        ancora = hashlib.sha256(arq.encode()).hexdigest()
        return f"{REPO_URL}/commit/{coleta['commit']}#diff-{ancora}"
    return f"{REPO_URL}/commits/main/{arq}"


def tabela(titulo_id: str, legenda: str, cab: list[str], linhas: list[list[str]]) -> str:
    th = "".join(f'<th scope="col">{c}</th>' for c in cab)
    corpo = "\n".join("<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>" for l in linhas)
    return (f'<div class="tabela-rolagem" role="region" aria-labelledby="{titulo_id}" tabindex="0">'
            f'<table><caption class="mut">{e(legenda)}</caption><thead><tr>{th}</tr></thead>'
            f"<tbody>\n{corpo}\n</tbody></table></div>")


def _data_iso(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%Y-%m-%d")


def _data_txt(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y")


def _hora_txt(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%H:%M")


def evento(iso: str, conteudo: str, acao: str = "") -> str:
    """Um evento da linha do tempo: autor (a coleta), hora, conteúdo e,
    quando há, a ação (o link para o diff no GitHub)."""
    link = f'\n<p class="lt-acao">{acao}</p>' if acao else ""
    return (f'<li class="lt-evento"><p class="lt-meta"><span class="lt-autor">Coleta do Observatório</span> · '
            f'<time datetime="{e(iso)}">{_hora_txt(iso)}</time></p>'
            f'<p class="lt-conteudo">{conteudo}</p>{link}</li>')


def linha_tempo(iso: str, eventos: list[str]) -> str:
    """Os eventos de uma coleta, agrupados pela data dela."""
    return (f'<div class="linha-tempo"><h3 class="lt-data"><time datetime="{_data_iso(iso)}">{_data_txt(iso)}</time></h3>\n'
            f'<ol class="lt-eventos">\n{"".join(eventos)}\n</ol></div>')


def secao_revisoes(c: dict) -> str:
    """Datas que já existiam e voltaram com outro valor, classificadas pela
    natureza da série e pelo estado do período NA HORA DA COLETA
    (tempo_series.classificar): o texto não muda quando a página é refeita.
    A apresentação é a EventTimeline do Refy (Mapa 2, item 3): eventos da
    coleta, agrupados pela data dela."""
    rev = c.get("revisoes", [])
    if not rev:
        return ('<h2 id="rev-t">Valores alterados</h2>\n<p>Nenhum valor já publicado mudou nesta coleta.</p>')
    tipos = [classificar("revisao", r["codigo"], r["data"], c["gerado_em"]) for r in rev]
    eventos = [evento(c["gerado_em"],
                      f"<strong>{e(r['nome'])}</strong> · {e(referencia(r['codigo'], r['data']))} · "
                      f"<strong>{e(rotulo_tipo(tipo))}</strong>: de {e(valor(r['antes']))} para {e(valor(r['depois']))}",
                      f'<a href="{link_diff(c, r["codigo"])}">ver no GitHub</a>')
               for r, tipo in zip(rev, tipos)]
    legenda = "".join(f"<li><strong>{e(rotulo_tipo(tipo))}.</strong> {e(explicacao_tipo(tipo))}</li>"
                      for tipo in dict.fromkeys(tipos))
    return (f'<h2 id="rev-t">Valores alterados ({len(rev)})</h2>\n'
            '<p>Datas que já estavam no histórico e voltaram do Banco Central com outro valor: '
            'é a mesma referência, com o valor anterior e o novo lado a lado.</p>\n'
            f'<ul class="mut">{legenda}</ul>\n'
            + linha_tempo(c["gerado_em"], eventos))


def variacao_obs(o: dict) -> str:
    """Variação da referência nova contra a anterior, na mesma régua da
    página da série (build_indicadores.variacao): percentual para cotação,
    estoque e índice; pontos percentuais para as demais naturezas. Sem
    referência anterior registrada, "—"."""
    if o.get("antes") is None:
        return "—"
    try:
        a = float(str(o["antes"]).replace(",", "."))
        b = float(str(o["valor"]).replace(",", "."))
    except ValueError:
        return "—"
    return variacao_serie(o["codigo"], a, b)


def secao_novas(c: dict) -> str:
    obs = c.get("novas", [])
    if not obs:
        return '<h2 id="novas-t">Observações novas</h2>\n<p>Nenhuma observação nova nesta coleta.</p>'
    eventos = []
    for o in obs:
        if o.get("antes") is not None:
            detalhe = (f"valor novo {e(valor(o['valor']))}; anterior da série {e(valor(o['antes']))}; "
                       f"variação {e(variacao_obs(o))}")
        else:
            detalhe = f"valor novo {e(valor(o['valor']))}; sem referência anterior registrada"
        eventos.append(evento(c["gerado_em"],
                              f"<strong>{e(o['nome'])}</strong> · {e(referencia(o['codigo'], o['data']))}: {detalhe}",
                              f'<a href="{link_diff(c, o["codigo"])}">ver no GitHub</a>'))
    return (f'<h2 id="novas-t">Observações novas ({len(obs)})</h2>\n'
            '<p>Datas que ainda não existiam no site. O valor anterior é o da referência anterior '
            'da mesma série (o dia ou o mês anterior, conforme a série), e a variação compara as '
            'duas referências. Quando a observação é a primeira da série, não há anterior e o '
            'evento diz isso.</p>\n'
            + linha_tempo(c["gerado_em"], eventos))


def secao_series_novas(c: dict) -> str:
    sn = c.get("series_novas", [])
    if not sn:
        return ""
    itens = "".join(f"<li>{e(s['nome'])}: {s['pontos']} pontos, sem versão anterior para comparar.</li>" for s in sn)
    return f'<h2>Séries publicadas pela primeira vez</h2>\n<ul>{itens}</ul>'


def verificacao(gerado_em: str | None) -> str:
    """Última verificação, separada da última mudança. Preenchida no navegador
    por mudancas.js (API pública do GitHub Actions); sem JS, a frase fixa."""
    return (f'<p data-verificacao data-publicado="{e(gerado_em or "")}" data-repo="{REPO}">'
            "<strong>Última verificação:</strong> a coleta tenta consultar o Banco Central de hora em hora. Quando nenhum "
            "dado muda, ela só renova o sinal de vida da última conferência, no máximo a cada 6 horas.</p>")


def corpo(dados: dict, versao: dict) -> str:
    coletas = dados.get("coletas") or []
    if not coletas:
        sha = versao.get("sha")
        atual = (f' Os dados no ar são os do commit <a href="{REPO_URL}/commit/{sha}">{e(sha[:7])}</a>.'
                 if sha else "")
        # EmptyState do Refy (Mapa 2, item 4): o vazio do diário, com o
        # título dizendo a situação e a mensagem dizendo o que vem depois.
        return (f'<div class="vazio"><p class="vazio-titulo">Primeira publicação desta página</p>'
                f'<p class="vazio-msg">Ainda não há uma coleta anterior registrada para comparar, '
                f'então não dá para dizer o que é novo e o que foi revisado.{atual}</p>'
                "<p>A partir da próxima coleta que trouxer dados novos, esta página lista as observações novas e as "
                "revisões, com o valor anterior e o novo.</p>"
                + verificacao(None) + "</div>")
    c = coletas[0]
    com = c.get("commit")
    base = c.get("base")
    sobre = (f' · commit <a href="{REPO_URL}/commit/{com}">{e(com[:7])}</a>' if com else "")
    comp = (f' · <a href="{REPO_URL}/compare/{base}...{com}">comparar com a versão anterior ({e(base[:7])})</a>'
            if com and base else "")
    sem_base = ("" if base else
                "<p>Esta coleta não tinha uma versão anterior registrada dos dados; a comparação vale só "
                "para as séries que já existiam.</p>")
    n_rev, n_obs = len(c.get("revisoes", [])), len(c.get("novas", []))
    resumo = f"{n_obs} observação(ões) nova(s) e {n_rev} valor(es) alterado(s)."
    html = (f'<div class="estado"><p><strong>Última mudança publicada:</strong> {e(quando(c["gerado_em"]))}{sobre}{comp}.</p>'
            f"<p>{resumo}</p>{sem_base}" + verificacao(c["gerado_em"]) + "</div>\n"
            + secao_revisoes(c) + "\n" + secao_novas(c) + "\n" + secao_series_novas(c))
    if len(coletas) > 1:
        grupos: dict[str, list[str]] = {}
        for k in coletas[1:]:
            acao = (f'<a href="{REPO_URL}/commit/{k["commit"]}">commit {e(k["commit"][:7])}</a>'
                    if k.get("commit") else "")
            ev = evento(k["gerado_em"],
                        f"{len(k.get('novas', []))} observação(ões) nova(s), "
                        f"{len(k.get('revisoes', []))} valor(es) alterado(s)", acao)
            grupos.setdefault(_data_iso(k["gerado_em"]), []).append(ev)
        blocos = "".join(
            f'<div class="linha-tempo"><h3 class="lt-data"><time datetime="{d}">{"/".join(reversed(d.split("-")))}</time></h3>\n'
            f'<ol class="lt-eventos">\n{"".join(evs)}\n</ol></div>'
            for d, evs in grupos.items())
        html += ("\n<h2>Coletas anteriores</h2>\n<p class=\"mut\">As últimas publicações guardadas no site. "
                 f'O histórico completo fica no <a href="{REPO_URL}/commits/main/data">Git</a>.</p>\n'
                 + blocos)
    return html


RODAPE = """
</main>
<footer>As séries vêm da <a href="https://www3.bcb.gov.br/sgspub/">API pública do SGS</a> do Banco Central e são
gravadas sem alteração. Cada coleta que muda algum dado vira um commit público no GitHub, e esta página mostra o
que a última trouxe.
</footer>
</div></body></html>
"""


def pagina(dados: dict, versao: dict) -> str:
    titulo = "O que mudou nesta coleta? Observações novas e revisões"
    desc = ("Quais indicadores ganharam dados novos e quais valores o Banco Central revisou na última coleta do "
            "Observatório de Taxas, com o valor anterior, o novo e o link para o commit.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("O que mudou nesta coleta?", URL)])
    ld = jsonld_script({"@context": "https://schema.org", "@type": "WebPage", "name": titulo, "description": desc,
                        "url": URL, "inLanguage": "pt-BR", "isPartOf": {"@id": f"{BASE_URL}/#website"}})
    ld += "\n" + jsonld_script({"@context": "https://schema.org", **crumb_ld})
    topo = head(titulo, desc, URL, ld, crumb_html, [])
    topo = topo.replace(CSP, CSP_PAGINA, 1).replace("</style>", CSS_PAGINA + "</style>", 1)
    topo = topo.replace("</head>", '<script src="../mudancas.js" defer></script>\n</head>', 1)
    return (topo + "<h1>O que mudou nesta coleta?</h1>\n"
            '<p class="mut">A coleta tenta consultar o SGS do Banco Central de hora em hora. Esta página separa as '
            "observações novas das revisões de valores que já estavam publicados.</p>\n"
            + corpo(dados, versao) + RODAPE)


def main() -> None:
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(pagina(le(FONTE, {}), le(VERSAO, {})), encoding="utf-8")
    print("mudancas/index.html: gerada.")


if __name__ == "__main__":
    main()
