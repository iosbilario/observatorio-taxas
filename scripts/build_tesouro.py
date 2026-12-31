#!/usr/bin/env python3
"""
build_tesouro.py — Página das taxas do Tesouro Direto: /tesouro-direto/.

Baixa o arquivo oficial "Taxas dos Títulos Ofertados pelo Tesouro Direto" do
Tesouro Transparente (conjunto de dados abertos, licença ODbL 1.0), guarda só
o dia-base mais recente em data/tesouro.json (espelho em docs/data/) e gera a
página com taxa e preço de compra e venda de cada título. O arquivo inteiro
tem o histórico desde 2004 e cerca de 14 MB; aqui fica só o recorte do dia,
que é o que a página mostra. Se o download falhar, a página sai do último
recorte guardado. Conteúdo informativo, sem recomendação de investimento.

    python scripts/build_tesouro.py
"""

from __future__ import annotations

import csv
import io
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402

BASE_URL = bi.BASE_URL
TESOURO_URL = f"{BASE_URL}/tesouro-direto/"
CKAN = ("https://www.tesourotransparente.gov.br/ckan/api/3/action/"
        "package_show?id=taxas-dos-titulos-ofertados-pelo-tesouro-direto")
CONJUNTO = ("https://www.tesourotransparente.gov.br/ckan/dataset/"
            "df56aa42-484a-4a59-8184-7676580c81e3")
ARQUIVO = ROOT / "data" / "tesouro.json"
OUT = ROOT / "docs" / "tesouro-direto" / "index.html"

FAMILIAS = ["Tesouro Selic", "Tesouro Prefixado", "Tesouro Prefixado com Juros Semestrais",
            "Tesouro IPCA+", "Tesouro IPCA+ com Juros Semestrais", "Tesouro Renda+",
            "Tesouro Educa+", "Tesouro IGPM+ com Juros Semestrais"]


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "observatorio-taxas"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def coletar() -> dict:
    pacote = json.loads(_get(CKAN))["result"]
    recurso = next(r for r in pacote["resources"] if r.get("format", "").upper() == "CSV")
    texto = _get(recurso["url"]).decode("utf-8-sig")
    linhas = list(csv.DictReader(io.StringIO(texto), delimiter=";"))
    if not linhas:
        raise ValueError("arquivo do Tesouro veio vazio")
    dia = max(l["Data Base"] for l in linhas)  # dd/mm/aaaa: compara por data abaixo
    dia = max(linhas, key=lambda l: datetime.strptime(l["Data Base"], "%d/%m/%Y"))["Data Base"]
    titulos = []
    for l in linhas:
        if l["Data Base"] != dia:
            continue
        def num(campo: str) -> float | None:
            v = (l.get(campo) or "").strip().replace(".", "").replace(",", ".")
            return float(v) if v else None
        titulos.append({
            "titulo": l["Tipo Titulo"].strip(),
            "vencimento": l["Data Vencimento"].strip(),
            "taxa_compra": num("Taxa Compra Manha"),
            "taxa_venda": num("Taxa Venda Manha"),
            "pu_compra": num("PU Compra Manha"),
            "pu_venda": num("PU Venda Manha"),
        })
    titulos.sort(key=lambda t: (FAMILIAS.index(t["titulo"]) if t["titulo"] in FAMILIAS else 99,
                                datetime.strptime(t["vencimento"], "%d/%m/%Y")))
    return {"fonte": "Tesouro Nacional, Tesouro Transparente, conjunto Taxas dos Títulos "
                     "Ofertados pelo Tesouro Direto (ODbL 1.0)",
            "conjunto": CONJUNTO, "data_base": dia, "titulos": titulos}


def atualizar() -> None:
    """Coleta e grava o retrato em data/ (passo do monitor.yml, --coletar). Em
    falha de rede, mantém o último guardado."""
    try:
        texto = json.dumps(coletar(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    except Exception as exc:  # noqa: BLE001 — rede fora ou fonte instável
        print(f"[aviso] Tesouro: coleta falhou ({exc}); {ARQUIVO.name} mantido.")
        return
    if not ARQUIVO.exists() or ARQUIVO.read_text(encoding="utf-8") != texto:
        ARQUIVO.write_text(texto, encoding="utf-8")


def carregar() -> dict:
    """Retrato guardado. A geração da página não acessa a rede."""
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


def pagina(dados: dict) -> str:
    dia = dados["data_base"]
    selic = next((t for t in dados["titulos"] if t["titulo"] == "Tesouro Selic"), None)
    ipca_longo = [t for t in dados["titulos"] if t["titulo"] == "Tesouro IPCA+"]
    destaque = ""
    if selic and selic["taxa_compra"] is not None:
        destaque = (f" O Tesouro Selic mais curto paga Selic + {fmt_num(selic['taxa_compra'], 2)}% ao ano "
                    "na compra.")
    title = "Tesouro Direto hoje: taxas e preços | Observatório de Taxas"
    desc = (f"Taxas e preços de compra e venda dos {len(dados['titulos'])} títulos do Tesouro Direto no "
            f"dia-base {dia}, do arquivo oficial do Tesouro Transparente.{destaque} Sem recomendação, "
            "só o dado oficial com a fonte.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Tesouro Direto", TESOURO_URL)])
    jsonld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    blocos, familia_atual = [], None
    for t in dados["titulos"]:
        if t["titulo"] != familia_atual:
            if familia_atual is not None:
                blocos.append("</tbody></table></div>")
            familia_atual = t["titulo"]
            blocos.append(f'<h2 class="grupo">{bi.e(familia_atual)}</h2>'
                          '<div class="rolagem"><table class="tabela-hub">'
                          f'<caption>{bi.e(familia_atual)} no dia-base {bi.e(dia)}</caption><thead><tr>'
                          '<th scope="col">Vencimento</th><th scope="col">Taxa de compra</th>'
                          '<th scope="col">Preço de compra</th><th scope="col">Taxa de venda</th>'
                          '<th scope="col">Preço de venda</th></tr></thead><tbody>')
        def taxa(v):
            return f"{fmt_num(v, 2)}% a.a." if v is not None else "—"
        def pu(v):
            return f"R$ {fmt_num(v, 2)}" if v is not None else "—"
        blocos.append(f"<tr><td>{bi.e(t['vencimento'])}</td>"
                      f"<td class=\"num\">{taxa(t['taxa_compra'])}</td>"
                      f"<td class=\"num\">{pu(t['pu_compra'])}</td>"
                      f"<td class=\"num\">{taxa(t['taxa_venda'])}</td>"
                      f"<td class=\"num\">{pu(t['pu_venda'])}</td></tr>")
    blocos.append("</tbody></table></div>")
    corpo = f"""<article>
<h1>Tesouro Direto hoje: taxas e preços</h1>
<p class="lead">No dia-base {dia}, o Tesouro Direto tinha {len(dados['titulos'])} títulos em oferta.
{destaque.strip()}</p>
<p class="mut">Compra é a ponta em que a pessoa compra do Tesouro, venda é a ponta em que vende de volta.
No Tesouro Selic e no IPCA+, a taxa é o percentual somado ao índice; no Prefixado, é a taxa nominal fechada
até o vencimento. As taxas são as indicativas da manhã do arquivo oficial, e mudam todo dia útil.</p>
{"".join(blocos)}
<section class="card" aria-labelledby="fonte-t"><h2 id="fonte-t">Fonte e licença</h2>
<p>Fonte: Tesouro Nacional, conjunto de dados abertos
<a href="{CONJUNTO}">Taxas dos Títulos Ofertados pelo Tesouro Direto</a> no Tesouro Transparente,
licença ODbL 1.0, com atribuição. O recorte desta página, em JSON, está em
<a href="{BASE_URL}/data/tesouro.json">tesouro.json</a>, e cada coleta que muda algum número vira um commit
no <a href="https://github.com/iosbilario/observatorio-taxas">repositório público</a>. Para comparar com o
CDI e a poupança nas taxas de hoje, veja o <a href="{BASE_URL}/comparador/">comparador Selic, CDI e IPCA</a>, o
<a href="{BASE_URL}/juro-real-hoje/">juro real de hoje</a> e o
<a href="{BASE_URL}/simulador-cdi/">simulador de CDI</a>. Conteúdo informativo, sem recomendação de
investimento.</p></section>
</article>"""
    return bi.head(title, desc, TESOURO_URL, jsonld, crumb_html) + corpo + bi.rodape(
        "Taxas e preços dos títulos produzidos pelo Tesouro Nacional (Tesouro Transparente)")


def main() -> None:
    dados = carregar()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(pagina(dados), encoding="utf-8")
    print(f"Página do Tesouro Direto gerada (dia-base {dados['data_base']}, "
          f"{len(dados['titulos'])} títulos).")


if __name__ == "__main__":
    if "--coletar" in sys.argv:
        atualizar()
    else:
        main()
