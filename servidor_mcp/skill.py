"""
skill.py — Skill servida pelo próprio servidor MCP (extensão Skills, SEP-2640).

Uma skill só, `consultar-observatorio`: o manual de uso das 4 ferramentas
deste servidor, entregue ao cliente junto com as ferramentas. O texto do
SKILL.md é GERADO a partir de catalogo.py a cada importação (mapa de séries
e lista de suspensas saem do catálogo), para a skill nunca envelhecer em
silêncio quando uma série entra ou sai. O teste anti-deriva em
tests/test_skill.py confere essa geração.

Formato (doc oficial "Serve skills from your MCP server", claude.com/docs):
o servidor declara `io.modelcontextprotocol/skills` e a capability
`resources` na resposta de `server/discover` (revisão 2026-07-28), responde
`skills/list` e `skills/get` com o manifesto (digest SHA-256 e tamanho de
cada arquivo) e serve os bytes por `resources/read`. Campos de frontmatter
como `allowed-tools` e `hooks` são ignorados pelos clientes nessa via: a
skill é só texto de orientação, não controla permissão nenhuma.
"""

from __future__ import annotations

import hashlib

from . import catalogo as cat

NOME = "consultar-observatorio"
URI = f"skill://{NOME}/SKILL.md"
DESCRICAO = (
    "Consulta indicadores econômicos brasileiros no servidor MCP do Observatório de Taxas "
    "(último valor, histórico, correção de valores e comparação entre séries), com as "
    "convenções de leitura das séries e a citação completa da fonte. Use ao responder "
    "perguntas sobre Selic, PTAX, CDI, inflação, crédito, dívida pública e outros "
    "indicadores do Brasil com as ferramentas deste servidor."
)
FRONTMATTER = {"name": NOME, "description": DESCRICAO}

TTL_MS = 300_000
CACHE_SCOPE = "private"


def _mapa_series() -> str:
    linhas = ["| Código SGS | Série | Apelidos aceitos |", "| --- | --- | --- |"]
    for cod, m in cat.SERIES.items():
        linhas.append(f"| {cod} | {m['nome']} | {', '.join(m['apelidos'])} |")
    return "\n".join(linhas)


def _suspensas() -> str:
    """Séries suspensas por padrão (produtor diferente do BCB), agrupadas."""
    grupos: dict[str, list[str]] = {}
    for cod, m in cat.SERIES.items():
        if m["produtor"] is not cat.BCB:
            grupos.setdefault(m["produtor"]["sigla"], []).append(f"{m['nome']} ({cod})")
    return "; ".join(f"{sigla}: {', '.join(nomes)}" for sigla, nomes in grupos.items())


def gerar_skill_md() -> str:
    """Texto completo do SKILL.md, com o mapa de séries gerado do catálogo."""
    return f"""---
name: {NOME}
description: {DESCRICAO}
---

# Consultar o Observatório de Taxas

## 1. Quando usar

Use as ferramentas deste servidor para responder sobre indicadores econômicos
brasileiros publicados pelo Observatório de Taxas: valor atual, histórico,
correção de um valor por um índice e comparação entre duas séries. Os dados
vêm do SGS do Banco Central, são conferidos em tentativas de hora em hora
(não são tempo real) e cada resposta traz a procedência completa.

## 2. Ferramentas e fluxo padrão

- `get_latest_indicator`: último valor de um indicador. Chame primeiro, para
  saber o valor vigente, a data de referência e a cobertura da série.
- `get_indicator_history`: pontos entre `data_inicial` e `data_final`
  (formatos AAAA-MM-DD ou AAAA-MM), até 500 pontos por chamada. Se a resposta
  trouxer `paginacao.proxima_data_inicial`, continue a partir dela quando
  precisar do período inteiro.
- `calculate_adjustment`: corrige um valor por um índice de variação mensal.
- `compare_indicators`: compara duas séries num período. Só alinha ponto a
  ponto séries de mesma natureza, unidade e periodicidade; nos demais casos,
  resume cada uma separadamente e explica o motivo.

O indicador pode ser o código SGS ou um apelido da tabela da seção 3.

## 3. Mapa de séries (gerado do catálogo do servidor)

{_mapa_series()}

## 4. Convenções de leitura

- **PTAX não é dólar comercial.** A série 1 é a PTAX de venda e a 10813 é a
  PTAX de compra, taxas de referência do Banco Central. É a PTAX que reajusta
  contratos, faturas e compromissos em dólar. Não existe série de "dólar
  comercial" neste servidor: não apresente a PTAX como cotação de balcão.
- **Selic tem três séries.** 432 é a meta decidida pelo Copom, 1178 é a taxa
  efetiva anualizada (base 252) e 4390 é a acumulada no mês. Para correção de
  valores, use a 4390; para "qual a Selic hoje", a resposta é a meta (432).
- **Sinal da NFSP.** No resultado primário (5793) e no nominal (5727),
  valor positivo significa déficit (necessidade de financiamento), e não
  superávit. Leia o sinal antes de resumir.
- **Natureza de cada série.** `variacao_mensal` é o percentual do mês e
  acumula por composição; `acumulado_12m` já vem composto pelo produtor, não
  some os meses; `taxa_anual` e `taxa_periodo` são níveis de taxa;
  `cotacao` é preço em reais por moeda; `indice` é número-índice;
  `taxa_nivel` é percentual de um total (carteira, PIB, força de trabalho);
  `estoque` é saldo na data de referência.

## 5. Séries suspensas por licenciamento

Por padrão, ficam suspensas as séries cujo produtor não é o Banco Central,
porque a redistribuição automatizada ainda não foi confirmada com cada
produtor: {_suspensas()}. Elas só são expostas quando o operador define
`OBS_MCP_LIBERAR_RESTRITAS=1`.

Se uma chamada devolver o erro `indicador_suspenso`, explique o motivo,
não tente outro apelido da mesma série, não substitua por uma série parecida
e não estime o número. Aponte a página do indicador no site do Observatório
e a página do produtor, onde o valor pode ser consultado.

## 6. Regra do cálculo de correção

`calculate_adjustment` aplica as variações mensais dos meses posteriores ao
mês inicial até o mês final, inclusive, a mesma regra da calculadora de
correção do site: fator = produto de (1 + variação/100) dos meses aplicados,
e valor final = valor original x fator. Um reajuste de 12 meses até julho de
2026 pede `data_inicial` 2025-07 e `data_final` 2026-07. Só séries de
natureza `variacao_mensal` servem de índice. Ao apresentar o resultado,
mostre a taxa acumulada, o fator, o valor final e a memória de cálculo que a
ferramenta devolve.

## 7. Citação obrigatória

Toda resposta com número deste servidor deve citar, a partir dos campos da
resposta da ferramenta: o produtor (`produtor`), o código SGS
(`codigo_sgs`), a unidade (`unidade`), a data de referência
(`data_referencia`), a data da última coleta (`data_ultima_coleta`) e o link
da página do indicador no Observatório (`url_observatorio`). Nunca apresente
um valor sem a fonte, e deixe claro que os dados são conferidos em tentativas
de hora em hora, não em tempo real.

## 8. Limites

- Até 500 pontos por chamada de histórico e 256 KB por resposta.
- Se o indicador não estiver no catálogo, a ferramenta devolve
  `indicador_desconhecido`: diga que o Observatório não acompanha essa série.
  Não substitua por outra parecida sem avisar, e não invente valores.
- Este servidor é somente de leitura: não registra, envia nem altera nada.
"""


TEXTO = gerar_skill_md()
_BYTES = TEXTO.encode("utf-8")
DIGEST = "sha256:" + hashlib.sha256(_BYTES).hexdigest()
TAMANHO = len(_BYTES)


def entrada() -> dict:
    """A entrada da skill no formato de `skills/list` e `skills/get`."""
    return {
        "uri": URI,
        "frontmatter": dict(FRONTMATTER),
        "resources": [{"uri": URI, "digest": DIGEST, "size": TAMANHO}],
    }


def resultado_lista() -> dict:
    return {"skills": [entrada()], "resultType": "complete", "ttlMs": TTL_MS, "cacheScope": CACHE_SCOPE}


def resultado_get(uri: str) -> dict | None:
    """Entrada de uma skill por URI; None se a URI não for a desta skill."""
    if uri != URI:
        return None
    return {"skill": entrada(), "resultType": "complete", "ttlMs": TTL_MS, "cacheScope": CACHE_SCOPE}
