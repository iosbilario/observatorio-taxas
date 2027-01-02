#!/usr/bin/env python3
"""
build_site.py — Gera o site inteiro em docs/, a pasta de build.

O repositório guarda só a fonte; docs/ é produto e está no .gitignore:

  - site/      páginas mantidas à mão, CSS, JS, fontes, imagens e áudios;
  - data/      séries e retratos coletados (o histórico auditável);
  - partials/, regras/, config.yml e os geradores de scripts/.

Passos: apaga docs/, copia site/ para lá, espelha os JSON públicos de data/
em docs/data/ e roda os geradores na ordem de PASSOS. É offline: a coleta
fica no monitor.yml e nos outros workflows, nunca aqui. Quem publica é o
.github/workflows/deploy.yml.

O build não altera arquivo versionado: o que os geradores mexerem em data/
volta ao que era no fim. A exceção é pedida: com --gravar-estado, ficam em
data/ as datas de mudança das páginas (sitemap_lastmod.json), o commit da
última coleta (mudancas.json) e os registros novos de divulgação
(publicacoes.json). Só o monitor.yml usa, e commita o resultado.

/historico/ e versao.json saem do histórico do Git, então o clone precisa
ser completo (fetch-depth: 0 no CI; git fetch --unshallow num clone raso).

    python scripts/build_site.py
    python -m http.server 8000 --bind 127.0.0.1 --directory docs
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTE = ROOT / "site"
DADOS = ROOT / "data"
SAIDA = ROOT / "docs"

# Dados públicos servidos em /data/. Lista fechada de propósito: arquivo novo
# em data/ só vai para o site se entrar aqui. stats.json e backlinks.json só
# existem em data/ com o modo privado da admin desligado (admin_privado.py).
ESPELHADOS = ("*_history.json", "series.json", "meta.json", "mudancas.json",
              "github.json", "focus.json", "tesouro.json",
              "ipca_regiao_grupo.json", "stats.json", "backlinks.json")

# A ordem importa: versao.json e o índice de versões vêm antes de quem os lê;
# sync_nav, adsense e csp_hashes vêm depois de tudo que escreve HTML.
VERSAO = ("versao_dados.py", "versoes_series.py")
# Só com --gravar-estado: o registro da divulgação nova precisa do commit dos
# dados e tem que existir antes das páginas que apontam para ele.
REGISTRO = "build_divulgacoes.py --registrar"
PASSOS = (
    "build_pages.py", "build_correcao.py", "build_indicadores.py",
    "build_ferramentas.py", "build_calculadoras.py", "build_guias.py",
    "build_mudancas.py", "build_divulgacoes.py", "build_calendario.py",
    "build_historico.py", "build_evolucao.py", "build_links.py",
    "render_index.py",
    "build_busca.py", "sync_nav.py", "adsense.py", "csp_hashes.py",
    "build_og.py",
)

# Rede de segurança do deploy: sem um destes, ou com páginas de menos, o
# build falha e o site no ar continua sendo o anterior.
ESSENCIAIS = (
    "index.html", "404.html", "embed.html", "var.html", "sitemap.xml",
    "feed.xml", "sitemap-noticias.xml", "noticias/feed.xml", "robots.txt", "ads.txt", ".well-known/security.txt",
    "openapi.json", "og-image.png", "data/series.json", "data/versao.json",
    "data/busca.json", "data/versoes/index.json",
    "indicadores/index.html", "reajuste/index.html", "noticias/index.html",
    "links/index.html",
    "en/index.html",
)
MINIMO_DE_PAGINAS = 1000


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def confere_ambiente() -> None:
    if git("ls-files", "--", "docs"):
        raise SystemExit("build_site: docs/ ainda tem arquivos versionados, e o build apagaria a pasta. "
                         "A fonte mora em site/.")
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise SystemExit("build_site: o clone precisa do histórico completo do Git (git fetch --unshallow).")


def prepara() -> None:
    shutil.rmtree(SAIDA, ignore_errors=True)
    shutil.copytree(FONTE, SAIDA)
    destino = SAIDA / "data"
    destino.mkdir(exist_ok=True)
    for padrao in ESPELHADOS:
        for arq in sorted(DADOS.glob(padrao)):
            shutil.copyfile(arq, destino / arq.name)


def estado_dos_dados() -> dict[Path, bytes]:
    return {arq: arq.read_bytes() for arq in DADOS.iterdir() if arq.is_file()}


def restaura(antes: dict[Path, bytes]) -> None:
    for arq in DADOS.iterdir():
        if arq.is_file() and arq not in antes:
            arq.unlink()
    for arq, conteudo in antes.items():
        if not arq.exists() or arq.read_bytes() != conteudo:
            arq.write_bytes(conteudo)


def problemas(saida: Path = SAIDA) -> list[str]:
    faltam = [f"falta {rel}" for rel in ESSENCIAIS if not (saida / rel).is_file()]
    paginas = sum(1 for _ in saida.rglob("*.html"))
    if paginas < MINIMO_DE_PAGINAS:
        faltam.append(f"só {paginas} páginas (mínimo {MINIMO_DE_PAGINAS})")
    return faltam


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gera o site em docs/.")
    ap.add_argument("--gravar-estado", action="store_true",
                    help="mantém em data/ o estado do build e registra divulgações novas (uso do monitor.yml)")
    args = ap.parse_args(argv)

    confere_ambiente()
    inicio = time.monotonic()
    antes = estado_dos_dados()
    prepara()
    try:
        for passo in (*VERSAO, *([REGISTRO] if args.gravar_estado else []), *PASSOS):
            print(f"== {passo}", flush=True)
            script, *opcoes = passo.split()
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *opcoes], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stdout[-4000:], r.stderr[-4000:], sep="\n", file=sys.stderr)
                print(f"build_site: {passo} falhou.", file=sys.stderr)
                return 1
    finally:
        if not args.gravar_estado:
            restaura(antes)

    erros = problemas()
    if erros:
        print("build_site: site incompleto: " + "; ".join(erros), file=sys.stderr)
        return 1
    print(f"site gerado em docs/ em {time.monotonic() - inicio:.0f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
