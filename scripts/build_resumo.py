#!/usr/bin/env python3
"""
build_resumo.py — Resumo do mês compartilhável: /resumo-do-mes/.

Página do fechamento do mês mais recente com os números principais, texto
pronto para copiar e colar (com a fonte e o link) e imagem gerada na
identidade do site (docs/resumo-do-mes/resumo.png, 1200x630, logo real e as
cores #0E1210 e #D9B54A). Pensada para gerar backlink e pauta social: quem
compartilha leva o número com a fonte junto.

    python scripts/build_resumo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_pages import acumulado, fmt_num, jsonld_script, migalhas  # noqa: E402

BASE_URL = bi.BASE_URL
RESUMO_URL = f"{BASE_URL}/resumo-do-mes/"
OUT_DIR = ROOT / "docs" / "resumo-do-mes"
FONTS = ROOT / "assets" / "fonts"

FUNDO = (14, 18, 16)          # #0E1210
OURO = (217, 181, 74)         # #D9B54A
PAPEL = (233, 230, 220)       # #E9E6DC
PAPEL_70 = (170, 168, 158)
LINHA = (58, 64, 60)


def por_mes(pts: list[dict]) -> dict[tuple[int, int], dict]:
    out: dict[tuple[int, int], dict] = {}
    for p in pts:
        out[(p["dt"].year, p["dt"].month)] = p
    return out


def numeros() -> tuple[int, int, list[tuple[str, str, str]]]:
    """(ano, mês fechado, [(rótulo, valor, fonte)]) do fechamento mais recente."""
    hist = {cod: bi.load_history(cod) for cod in (432, 433, 13522, 189, 4391, 1, 24369)}
    ano, mes = max(por_mes(hist[433]).keys())
    nome_mes = f"{bi.MESES[mes - 1]} de {ano}"

    def do_mes(cod: int) -> dict:
        return por_mes(hist[cod])[(ano, mes)]

    def ac12(cod: int) -> float:
        janela = [p for p in hist[cod] if (p["dt"].year, p["dt"].month) <= (ano, mes)][-12:]
        return acumulado(janela)

    desemp = max((p for p in hist[24369] if (p["dt"].year, p["dt"].month) <= (ano, mes)),
                 key=lambda p: p["dt"])
    itens = [
        ("Meta Selic", bi.valor(432, do_mes(432)["valor"]), "Banco Central, SGS 432"),
        (f"IPCA de {bi.MESES[mes - 1]}", bi.valor(433, do_mes(433)["valor"]), "IBGE, SGS 433"),
        ("IPCA em 12 meses", f"{fmt_num(ac12(433), 2)}%", "IBGE, SGS 433"),
        (f"IGP-M de {bi.MESES[mes - 1]}", bi.valor(189, do_mes(189)["valor"]), "FGV IBRE, SGS 189"),
        ("IGP-M em 12 meses", f"{fmt_num(ac12(189), 2)}%", "FGV IBRE, SGS 189"),
        (f"CDI de {bi.MESES[mes - 1]}", bi.valor(4391, do_mes(4391)["valor"]), "B3, SGS 4391"),
        ("Dólar no fim do mês", bi.valor(1, do_mes(1)["valor"]), "Banco Central, SGS 1 (PTAX venda)"),
        ("Taxa de desemprego", bi.valor(24369, desemp["valor"]),
         f"IBGE, SGS 24369, trimestre até {bi.MESES[desemp['dt'].month - 1]} de {desemp['dt'].year}"),
    ]
    return ano, mes, itens


def texto_pronto(ano: int, mes: int, itens: list[tuple[str, str, str]]) -> str:
    nome_mes = f"{bi.MESES[mes - 1]} de {ano}"
    linhas = [f"Fechamento de {nome_mes}, com a fonte de cada número:", ""]
    linhas += [f"{rotulo}: {valor} ({fonte})" for rotulo, valor, fonte in itens]
    linhas += ["", f"Dados oficiais coletados e versionados pelo Observatório de Taxas: {RESUMO_URL}"]
    return "\n".join(linhas)


def imagem(ano: int, mes: int, itens: list[tuple[str, str, str]]) -> None:
    """Card 1200x630 na identidade do site, com a marca real do favicon."""
    img = Image.new("RGB", (1200, 630), FUNDO)
    d = ImageDraw.Draw(img)
    serif = ImageFont.truetype(str(FONTS / "IBMPlexSerif-Regular.ttf"), 54)
    mono = ImageFont.truetype(str(FONTS / "IBMPlexMono-Regular.ttf"), 21)
    rotulo_f = ImageFont.truetype(str(FONTS / "IBMPlexMono-Regular.ttf"), 20)
    valor_f = ImageFont.truetype(str(FONTS / "Manrope[wght].ttf"), 40)
    try:
        valor_f.set_variation_by_axes([700])
    except Exception:
        pass
    # Marca: quadrado arredondado com a polilinha dourada de docs/favicon.svg
    # (viewBox 32, pontos 4,22 12,14 18,18 28,6).
    x0, y0, lado = 72, 56, 64
    d.rounded_rectangle([x0, y0, x0 + lado, y0 + lado], radius=14, fill=(22, 27, 24),
                        outline=LINHA, width=1)
    pontos = [(x0 + px * lado / 32, y0 + py * lado / 32) for px, py in
              [(4, 22), (12, 14), (18, 18), (28, 6)]]
    d.line(pontos, fill=OURO, width=6, joint="curve")
    for px, py in pontos:
        d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=OURO)
    d.text((x0 + lado + 24, y0 + 6), "OBSERVATÓRIO DE TAXAS", font=mono, fill=PAPEL_70)
    d.text((x0 + lado + 24, y0 + 36), "Indicadores do Brasil, hoje.", font=mono, fill=OURO)
    d.text((72, 150), f"Fechamento de {bi.MESES[mes - 1]} de {ano}", font=serif, fill=PAPEL)
    # Grade 4x2 com os oito números.
    col_w, linha_y = 264, [262, 412]
    for i, (rotulo, valor, _fonte) in enumerate(itens):
        x = 72 + (i % 4) * col_w
        y = linha_y[i // 4]
        d.line([x, y - 18, x + col_w - 28, y - 18], fill=LINHA, width=1)
        d.text((x, y), rotulo.upper()[:26], font=rotulo_f, fill=PAPEL_70)
        d.text((x, y + 34), valor, font=valor_f, fill=PAPEL)
    d.text((72, 566), "Fonte de cada número em observatoriodetaxas.tec.br/resumo-do-mes/",
           font=mono, fill=PAPEL_70)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img.save(OUT_DIR / "resumo.png")


def pagina(ano: int, mes: int, itens: list[tuple[str, str, str]]) -> str:
    nome_mes = f"{bi.MESES[mes - 1]} de {ano}"
    texto = texto_pronto(ano, mes, itens)
    title = f"Resumo do mês: fechamento de {nome_mes} | Observatório de Taxas"
    desc = (f"Os números do fechamento de {nome_mes} com a fonte de cada um, texto pronto para copiar e "
            "imagem para compartilhar. Dados oficiais do Banco Central, IBGE, FGV e B3.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Resumo do mês", RESUMO_URL)])
    jsonld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    linhas = "".join(f"<tr><td>{bi.e(r)}</td><td class=\"num\">{bi.e(v)}</td><td>{bi.e(f)}</td></tr>"
                     for r, v, f in itens)
    corpo = f"""<article>
<h1>Resumo do mês: fechamento de {nome_mes}</h1>
<p class="lead">Os números do fechamento de {nome_mes}, com a fonte de cada um. Abaixo tem o texto pronto
para copiar e a imagem para compartilhar, do jeito que saem daqui, com a fonte junto.</p>
<div class="rolagem"><table class="tabela-hub"><caption>Resumo do fechamento de {nome_mes}</caption><thead><tr><th scope="col">Indicador</th>
<th scope="col">Valor</th><th scope="col">Fonte</th></tr></thead><tbody>{linhas}</tbody></table></div>
<section class="card" aria-labelledby="texto-t"><h2 id="texto-t">Texto pronto para copiar</h2>
<textarea readonly rows="13" aria-label="Texto do fechamento de {nome_mes} pronto para copiar">{bi.e(texto)}</textarea>
</section>
<section class="card" aria-labelledby="img-t"><h2 id="img-t">Imagem para compartilhar</h2>
<p><img src="{RESUMO_URL}resumo.png" alt="Card do fechamento de {nome_mes} com os oito números principais"
width="1200" height="630" style="max-width:100%;height:auto;border-radius:10px"/></p>
<p><a class="pill" href="{RESUMO_URL}resumo.png" download>Baixar a imagem (PNG)</a></p>
</section>
<p class="mut">O retrato completo do mês, com todos os indicadores lado a lado, está em
<a href="{bi.HUB_URL}{bi.MESES[mes - 1]}-{ano}/">índices de {nome_mes}</a>, e o histórico de cada
indicador fica em <a href="{bi.HUB_URL}">Indicadores</a>. Esta página é refeita a cada
coleta e sempre mostra o mês fechado mais recente.</p>
</article>"""
    html = bi.head(title, desc, RESUMO_URL, jsonld, crumb_html) + corpo + bi.rodape(
        "IPCA e desocupação produzidos pelo IBGE; IGP-M pela FGV IBRE; CDI pela B3; "
        "meta Selic e dólar pelo Banco Central do Brasil")
    return html.replace(f'<meta property="og:image" content="{BASE_URL}/og-image.png"/>',
                        f'<meta property="og:image" content="{RESUMO_URL}resumo.png"/>')


def main() -> None:
    ano, mes, itens = numeros()
    imagem(ano, mes, itens)
    (OUT_DIR / "index.html").write_text(pagina(ano, mes, itens), encoding="utf-8")
    print(f"Resumo do mês gerado (fechamento de {bi.MESES[mes - 1]} de {ano}).")


if __name__ == "__main__":
    main()
