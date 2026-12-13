"""Núcleo bilíngue do site: quais páginas têm par PT/EN.

Fonte única usada por build_en.py (gera as páginas EN), sync_nav.py
(seletor de idioma e hreflang) e pelos testes. Caminhos relativos a docs/,
sem barra inicial, com barra final nas pastas. A versão EN mora sob en/
espelhando o caminho PT: indicadores/ipca/ <-> en/indicadores/ipca/.
"""

from __future__ import annotations

# Páginas do núcleo além das 27 séries (slugs vêm de build_indicadores.PAGINAS).
PAGINAS_NUCLEO = [
    "",                    # home
    "indicadores/",        # índice de indicadores
    "reajuste/",           # hub de calculadoras
    "correcao/",
    "comparador/",
    "simulador-cdi/",
    "mcp/",
    "dados/",
    "focus/",
    "tesouro-direto/",
]


def caminhos_nucleo(slugs: list[str]) -> list[str]:
    """Todos os caminhos PT que têm par EN, incluindo as séries."""
    return PAGINAS_NUCLEO + [f"indicadores/{s}/" for s in slugs]


def par_en(rel: str, nucleo: set[str]) -> str | None:
    """Caminho EN equivalente de uma página PT, ou None se fora do núcleo.

    rel é o caminho do arquivo relativo a docs/ (ex.: indicadores/ipca/index.html).
    """
    caminho = rel[: -len("index.html")] if rel.endswith("index.html") else rel
    if caminho == "index.html":
        caminho = ""
    if caminho in nucleo:
        return "en/" + caminho
    return None


def par_pt(rel: str) -> str:
    """Caminho PT equivalente de uma página EN (en/indicadores/ipca/index.html)."""
    assert rel.startswith("en/")
    resto = rel[len("en/"):]
    return resto if resto else "index.html"
