#!/usr/bin/env python3
"""Subset das fontes self-hosted de docs/fonts/ para o que o site usa.

As fontes originais já são subconjuntos latinos, mas carregam glifos e
faixas de eixo variável que nenhuma página usa. Este script, rodado à
mão quando uma fonte é trocada ou atualizada, reduz cada arquivo para:

  - caracteres do português e do inglês, dígitos e pontuação completa
    (latim básico + suplemento latino-1 inteiro, para texto digitado nas
    calculadoras não cair em fonte de reserva);
  - símbolos que o site usa ou pode usar em número e contrato
    (setas, menos tipográfico, comparações, euro, aspas, reticências);
  - eixos variáveis limitados ao que o CSS declara: Fraunces peso
    500 a 700 e tamanho ótico até 72, Archivo 400 a 600, Source Sans 3
    400 a 700, Manrope 400 a 800.

Recurso de layout nenhum é removido (--layout-features=*): números
tabulares, ligaduras e kerning continuam como na fonte cheia, e a
aparência não muda. Nome e licença viajam no arquivo (--name-IDs=*).

Uso (fonttools não é dependência do site, só desta manutenção):

    pip install fonttools brotli
    python scripts/subset_fontes.py

Rodar de novo sobre fontes já subsetadas é seguro e não muda o
resultado de forma relevante.
"""

from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / "docs" / "fonts"

UNICODES = (
    "U+0020-007E,U+00A0-00FF,"
    "U+0152,U+0153,U+0160,U+0161,U+0178,U+017D,U+017E,U+0192,U+02C6,U+02DC,"
    "U+2013,U+2014,U+2018,U+2019,U+201C,U+201D,U+2026,U+2039,U+203A,"
    "U+20AC,U+2122,U+2190,U+2191,U+2192,U+2193,U+2212,"
    "U+2248,U+2260,U+2264,U+2265,U+2713"
)

# Faixas de eixo variável por arquivo, iguais às declaradas no CSS.
EIXOS = {
    "fraunces.woff2": {"wght": (500, 700), "opsz": (9, 72)},
    "archivo.woff2": {"wght": (400, 600)},
    "sourcesans3-latin-0.woff2": {"wght": (400, 700)},
    "manrope-latin-0.woff2": {"wght": (400, 800)},
}


def main() -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    for caminho in sorted(FONTES.glob("*.woff2")):
        antes = caminho.stat().st_size
        origem = caminho
        limites = EIXOS.get(caminho.name)
        if limites:
            fonte = TTFont(caminho)
            instantiateVariableFont(fonte, limites, inplace=True)
            fonte.flavor = "woff2"
            origem = caminho.with_suffix(".inst.woff2")
            fonte.save(origem)
        destino = caminho.with_suffix(".sub.woff2")
        subset.main([
            str(origem),
            f"--output-file={destino}",
            "--flavor=woff2",
            f"--unicodes={UNICODES}",
            "--layout-features=*",
            "--name-IDs=*",
            "--notdef-outline",
            "--recommended-glyphs",
        ])
        if origem != caminho:
            origem.unlink()
        os.replace(destino, caminho)
        print(f"{caminho.name}: {antes} -> {caminho.stat().st_size} bytes")


if __name__ == "__main__":
    main()
