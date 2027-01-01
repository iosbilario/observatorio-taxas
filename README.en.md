<p align="center">
  <a href="https://observatoriodetaxas.tec.br/en/?utm_source=github&utm_campaign=readme">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/readme/banner-escuro.svg">
      <img src="assets/readme/banner.svg" width="100%" alt="Observatório de Taxas. Numbers change. History stays. Brazilian economic indicators, versioned historical series and free tools to look up, compare and calculate.">
    </picture>
  </a>
</p>

<p align="center"><sub><a href="README.md">Leia em português</a> · <b>English</b></sub></p>

<p align="center">
  <a href="https://observatoriodetaxas.tec.br/en/?utm_source=github&utm_campaign=readme"><b>Website</b></a> ·
  <a href="https://observatoriodetaxas.tec.br/en/indicadores/?utm_source=github&utm_campaign=readme">Indicators</a> ·
  <a href="https://observatoriodetaxas.tec.br/comparador/?utm_source=github&utm_campaign=readme">Comparator</a> ·
  <a href="https://observatoriodetaxas.tec.br/simulador-cdi/?utm_source=github&utm_campaign=readme">CDI simulator</a> ·
  <a href="https://observatoriodetaxas.tec.br/reajuste/?utm_source=github&utm_campaign=readme">Contract adjustment</a> ·
  <a href="https://observatoriodetaxas.tec.br/en/correcao/?utm_source=github&utm_campaign=readme">Monetary correction</a> ·
  <a href="https://observatoriodetaxas.tec.br/taxas-de-juros/?utm_source=github&utm_campaign=readme">Credit rates by bank</a> ·
  <a href="https://observatoriodetaxas.tec.br/combustiveis/?utm_source=github&utm_campaign=readme">Fuel prices</a> ·
  <a href="https://observatoriodetaxas.tec.br/guias/?utm_source=github&utm_campaign=readme">Guides</a> ·
  <a href="https://observatoriodetaxas.tec.br/var.html?utm_source=github&utm_campaign=readme">VAR</a> ·
  <a href="https://observatoriodetaxas.tec.br/en/dados/?utm_source=github&utm_campaign=readme">Open data</a> ·
  <a href="https://chatgpt.com/plugins/plugin_asdk_app_6af615624cb08191ae41993bad0b6279">ChatGPT plugin</a> ·
  <a href="https://claude.ai/directory/connectors/observatorio-de-taxas">Claude connector</a> ·
  <a href="https://observatoriodetaxas.tec.br/en/mcp/?utm_source=github&utm_campaign=readme">MCP</a> ·
  <a href="https://github.com/iosbilario/observatorio-taxas/wiki">Wiki</a> ·
  <a href="desenvolvimento/GUIA.md">Developer guide</a> ·
  <a href="https://observatoriodetaxas.tec.br/apoie/?utm_source=github&utm_campaign=readme">Support</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/code-MIT-green" alt="Code license: MIT"></a>
  <a href="LICENSE-DADOS.md"><img src="https://img.shields.io/badge/data-ODbL%201.0%20(BCB)-blue" alt="License of the Banco Central series: ODbL 1.0"></a>
  <a href="https://github.com/iosbilario/observatorio-taxas/actions/workflows/monitor.yml"><img src="https://img.shields.io/github/actions/workflow/status/iosbilario/observatorio-taxas/monitor.yml?label=collection" alt="Automatic collection status (monitor.yml)"></a>
  <a href="https://github.com/iosbilario/observatorio-taxas/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/iosbilario/observatorio-taxas/validate.yml?label=tests" alt="Test status (validate.yml)"></a>
  <a href="https://github.com/iosbilario/observatorio-taxas/releases/latest"><img src="https://img.shields.io/github/v/release/iosbilario/observatorio-taxas?label=release" alt="Latest version"></a>
  <a href="desenvolvimento/GUIA.md"><img src="https://img.shields.io/badge/python-%E2%89%A53.12-blue" alt="Python 3.12 or newer"></a>
  <a href="https://github.com/iosbilario/observatorio-taxas/commits/main"><img src="https://img.shields.io/github/last-commit/iosbilario/observatorio-taxas?label=last%20commit" alt="Date of the last commit"></a>
  <a href="https://github.com/iosbilario/observatorio-taxas/stargazers"><img src="https://img.shields.io/github/stars/iosbilario/observatorio-taxas?style=social" alt="GitHub stars"></a>
  <br>
  <a href="https://observatoriodetaxas.tec.br/en/?utm_source=github&utm_campaign=readme"><img src="https://img.shields.io/website?url=https%3A%2F%2Fobservatoriodetaxas.tec.br&label=website" alt="Website status"></a>
  <a href="https://mcptry.com/servers/io.github.iosbilario/observatorio-de-taxas"><img src="https://mcptry.com/badge/io.github.iosbilario/observatorio-de-taxas" alt="MCP server verified by mcptry, live score and status"></a>
  <a href="https://glama.ai/mcp/connectors/io.github.iosbilario/observatorio-de-taxas"><img src="https://glama.ai/mcp/connectors/io.github.iosbilario/observatorio-de-taxas/badges/score.svg" alt="MCP server on Glama, ownership verified"></a>
  <a href="https://mcpservers.org/servers/iosbilario/observatorio-taxas"><img src="https://mcpservers.org/badge.svg" alt="Listed on mcpservers.org"></a>
  <a href="https://observatoriodetaxas.tec.br/en/indicadores/?utm_source=github&utm_campaign=readme"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fobservatoriodetaxas.tec.br%2Fdata%2Fseries.json&query=%24.length&label=series&color=1B5FAB" alt="Number of tracked series"></a>
  <a href="https://observatoriodetaxas.tec.br/data/meta.json"><img src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fobservatoriodetaxas.tec.br%2Fdata%2Fmeta.json&query=%24.gerado_em_fmt&label=last%20collection&color=111113" alt="Time of the last collection that changed something"></a>
  <a href="https://doi.org/10.5281/zenodo.24151062"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.24151062.svg" alt="DOI 10.5281/zenodo.24151062 (all versions, Zenodo)"></a>
  <a href="https://refy.design/"><img src="https://img.shields.io/badge/design-Refy%20Design-B9431D" alt="Interface built with Refy Design"></a>
</p>

Observatório de Taxas (Rates Observatory) publishes Brazilian economic
indicators (Selic, IPCA, INPC, IGP-M, CDI, exchange rates, credit,
unemployment and more, 49 series) with the full history behind every number.
A robot tries to collect the series every hour and records each change as a commit
in this repository. The site is static, free and needs no account, with light
and dark modes built with [Refy Design](https://refy.design/). The core of
the site also exists in English, at
[observatoriodetaxas.tec.br/en](https://observatoriodetaxas.tec.br/en/?utm_source=github&utm_campaign=readme):
home page, all 49 series, calculators, MCP and open data, generated from the
same data. The sitemap holds 1,064 URLs.

## Meet the Observatory

Anyone adjusting a rent, correcting an amount or checking a claim about the
economy usually finds this month's number, but not the path to it: where it
came from, when it changed, how it was calculated.

The Observatory keeps that path:

- **Official data.** The numbers come from the public SGS API (the Banco
  Central's time series system), which distributes its own series and series
  from other agencies. Every page says who produces the index. The exception
  is the credit interest rates per financial institution, which come from
  the Olinda taxaJuros v2 service, from the same Banco Central, collected
  weekly, and the fuel prices, which come from the ANP Fuel Price Survey
  (LPC), collected on Saturdays and Tuesdays.
- **Versioned history.** Every collection that changes a value becomes a
  commit. Git history is the timeline of each indicator, and any published
  number can be checked at the exact point where it entered.
- **Available in four forms.** HTML pages (readable without JavaScript),
  JSON and CSV files under [open data](https://observatoriodetaxas.tec.br/en/dados/?utm_source=github&utm_campaign=readme),
  charts to embed in other sites, and an MCP server for assistants such as
  ChatGPT and Claude.
- **Made to be read.** The home page answers the questions of the day ("What
  is the Selic today?", "How much will rent go up?") in one sentence, with
  the number, the monthly change (▲ ▼ ■) and the reference date. Each
  adjustment month gets its own reading, and six guides explain how to use
  the numbers.
- **Independent and free.** The site is static, with no database and no ads.
  The MCP server runs separately, on Render's free plan, and only reads the
  JSON files the site publishes. A project maintained by LBP Tecnologia.

## Tools

| Tool | What it does | Link |
| --- | --- | --- |
| Panel | The five questions of the day (Selic, inflation, dollar, rent, unemployment) answered in one sentence, with the monthly change, plus the remaining indicators | [observatoriodetaxas.tec.br/en](https://observatoriodetaxas.tec.br/en/?utm_source=github&utm_campaign=readme) |
| Indicators | One page per series (49) with current value, context, last 12 months and technical sheet, plus a table with all of them | [/en/indicadores/](https://observatoriodetaxas.tec.br/en/indicadores/?utm_source=github&utm_campaign=readme) |
| Comparator | Selic, CDI and IPCA accumulated over any period, with chart, month-by-month table and shareable link | [/comparador/](https://observatoriodetaxas.tec.br/comparador/?utm_source=github&utm_campaign=readme) |
| CDI simulator | What X% of CDI earns with the daily DI rate, CDB income tax and IOF, period inflation and a CSV calculation record | [/simulador-cdi/](https://observatoriodetaxas.tec.br/simulador-cdi/?utm_source=github&utm_campaign=readme) |
| Contract adjustment | 12-month accumulated rate, factor and calculator by index and month: one page for each month since December 2015, with a reading of the month (what changed and why, position in history, comparison with other indexes) and a statement you can copy, with a link that redoes the math on the same data version | [/reajuste/](https://observatoriodetaxas.tec.br/reajuste/?utm_source=github&utm_campaign=readme) |
| Contract evolution | A contract's value at each anniversary since the start, by one index, compared with another. The value never leaves the browser | [/reajuste/evolucao/](https://observatoriodetaxas.tec.br/reajuste/evolucao/?utm_source=github&utm_campaign=readme) |
| Monetary correction | Updates an amount between two dates by IPCA, IGP-M, INPC or IGP-DI | [/en/correcao/](https://observatoriodetaxas.tec.br/en/correcao/?utm_source=github&utm_campaign=readme) |
| Correction with fine and interest | Monetary correction with late fee and default interest, the math open line by line, with a double-counting warning for Selic and the legal rate | [/correcao-monetaria-com-multa-e-juros/](https://observatoriodetaxas.tec.br/correcao-monetaria-com-multa-e-juros/?utm_source=github&utm_campaign=readme) |
| Focus bulletin | Median market projections for IPCA, Selic, GDP, dollar and more, for the current year and the next three, with the four-week change | [/en/focus/](https://observatoriodetaxas.tec.br/en/focus/?utm_source=github&utm_campaign=readme) |
| Tesouro Direto | Buy and sell rates and prices of the day's federal bonds, from the official Tesouro Transparente file | [/en/tesouro-direto/](https://observatoriodetaxas.tec.br/en/tesouro-direto/?utm_source=github&utm_campaign=readme) |
| IPCA by region and group | Ranking of the 16 surveyed areas and each group's contribution to the month's index, from IBGE's SIDRA table 7060 | [/indicadores/ipca-por-regiao/](https://observatoriodetaxas.tec.br/indicadores/ipca-por-regiao/?utm_source=github&utm_campaign=readme) |
| Month in review | The closed month's numbers on one page, with copy-ready text and an image to share | [/resumo-do-mes/](https://observatoriodetaxas.tec.br/resumo-do-mes/?utm_source=github&utm_campaign=readme) |
| Guides | Rent adjustment, IPCA vs INPC vs IGP-M vs IGP-DI, accumulated-rate math, monetary correction, Selic and PTAX dollar, with examples updated at every collection | [/guias/](https://observatoriodetaxas.tec.br/guias/?utm_source=github&utm_campaign=readme) |
| Rewind | The economy month by month, like a timeline of commits | [/rebobinar.html](https://observatoriodetaxas.tec.br/rebobinar.html?utm_source=github&utm_campaign=readme) |
| Economy VAR | Checks a claim by comparing two periods of a series and issues a receipt with a permanent link, redone on the data commit it used | [/var.html](https://observatoriodetaxas.tec.br/var.html?utm_source=github&utm_campaign=readme) |
| Releases | One permanent page per release (monthly IPCA, CDI against IPCA, weekly PTAX), with CSV and RSS | [/divulgacoes/](https://observatoriodetaxas.tec.br/divulgacoes/?utm_source=github&utm_campaign=readme) · [RSS](https://observatoriodetaxas.tec.br/feed.xml) |
| Calendar | Upcoming IPCA and IPCA-15 releases (IBGE) and Copom meetings, with the official source of each date | [/calendario/](https://observatoriodetaxas.tec.br/calendario/?utm_source=github&utm_campaign=readme) |
| Week agenda | The week's releases (IPCA, IPCA-15 and Copom), day by day, with each event's status (in Portuguese) | [/calendario/semana/](https://observatoriodetaxas.tec.br/calendario/semana/?utm_source=github&utm_campaign=readme) |
| PTAX by date | The dollar (buy and sell) and euro PTAX on any day since 1994, from the Central Bank's official bulletins (in Portuguese) | [/ptax-por-data/](https://observatoriodetaxas.tec.br/ptax-por-data/?utm_source=github&utm_campaign=readme) |
| PTAX year by year | Dollar and euro PTAX month by month since 1994: each month's close, average, high and low, one page per year (in Portuguese) | [/ptax/](https://observatoriodetaxas.tec.br/ptax/?utm_source=github&utm_campaign=readme) |
| IPCA-E | The IPCA-15 accumulated over the quarter, derived from the official series, with the three months behind each quarter (in Portuguese) | [/ipca-e/](https://observatoriodetaxas.tec.br/ipca-e/?utm_source=github&utm_campaign=readme) |
| Savings month by month | The savings account yield of the last 24 months, with the same month's TR and CDI beside it (in Portuguese) | [/poupanca-mes-a-mes/](https://observatoriodetaxas.tec.br/poupanca-mes-a-mes/?utm_source=github&utm_campaign=readme) |
| Credit rates by bank | The average rate of 29 credit modalities per financial institution, in the Banco Central windows (Olinda taxaJuros v2), with the full table per modality (in Portuguese) | [/taxas-de-juros/](https://observatoriodetaxas.tec.br/taxas-de-juros/?utm_source=github&utm_campaign=readme) |
| Fuel prices | The weekly average prices of regular gasoline, ethanol, diesel, CNG and the LPG cylinder from the ANP Fuel Price Survey, with monthly history since 2001 and one page per state with gasoline and the cylinder (in Portuguese) | [/combustiveis/](https://observatoriodetaxas.tec.br/combustiveis/?utm_source=github&utm_campaign=readme) |
| What changed in this collection? | New observations and changed values in the latest collection, separating open periods from closed ones | [/mudancas/](https://observatoriodetaxas.tec.br/mudancas/?utm_source=github&utm_campaign=readme) |
| Historical version | The series as the Observatory recorded it up to a date, compared with the current one, with a shareable link | [/historico/](https://observatoriodetaxas.tec.br/historico/?utm_source=github&utm_campaign=readme) |
| Retransmissora | Generates the code to embed a chart that updates itself | [/retransmissora.html](https://observatoriodetaxas.tec.br/retransmissora.html?utm_source=github&utm_campaign=readme) |
| Open data | All 49 series in JSON and in CSV formatted for Brazilian Excel, with producer, license and latest value of each | [/en/dados/](https://observatoriodetaxas.tec.br/en/dados/?utm_source=github&utm_campaign=readme) |
| MCP server | Query indicators, series and calculations from inside ChatGPT, Claude and other MCP clients | [/en/mcp/](https://observatoriodetaxas.tec.br/en/mcp/?utm_source=github&utm_campaign=readme) |

## MCP server (ChatGPT and Claude)

A public [MCP](https://modelcontextprotocol.io/) server, free, no login and
read-only, at `https://observatorio-taxas-mcp.onrender.com/mcp` (Streamable
HTTP). The code lives in [`servidor_mcp/`](servidor_mcp/).

| Tool | What it does |
| --- | --- |
| `get_latest_indicator` | Latest published value, with unit, reference date, collection date, producer and SGS code |
| `get_indicator_history` | Series between two dates, up to 500 points per call, with pagination |
| `calculate_adjustment` | Corrects an amount by a monthly index between two months, with formula and calculation record |
| `compare_indicators` | Compares two indicators; aligns point by point only series of the same nature and unit |

- **Same numbers as the site.** The server reads the JSON published under
  `/data/` and imports the site's calculation functions (`fator_periodo` and
  `acumulado`). There is no parallel formula.
- **Exposed series:** only the Banco Central ones (ODbL 1.0), including
  credit, international reserves, net debt and TJLP. IPCA, IPCA-15, INPC and
  unemployment (IBGE), IGP-M and IGP-DI (FGV IBRE) and CDI (B3) stay suspended
  in the MCP until redistribution terms are confirmed with the producers.
- **Privacy:** it receives only the query parameters and stores neither
  parameters nor IP. See the [MCP section of the privacy policy](https://observatoriodetaxas.tec.br/privacidade/?utm_source=github&utm_campaign=readme#mcp-t).
- **On ChatGPT:** the official plugin has been in the directory since
  2026-11-24: [Observatório de Taxas on ChatGPT](https://chatgpt.com/plugins/plugin_asdk_app_6af615624cb08191ae41993bad0b6279).
  A usage guide with real screenshots, including a daily dollar alert with a
  scheduled task: [how to use Observatório de Taxas on ChatGPT](https://lbptecnologia.com.br/blog/observatorio-de-taxas-no-chatgpt/) (in Portuguese).
- **On Claude:** approved as a community connector in the Claude directory
  on 2026-12-13: [Observatório de Taxas on Claude](https://claude.ai/directory/connectors/observatorio-de-taxas).
  A community connector is not the same as a connector verified by Anthropic.
- **On other MCP clients:** step by step at
  [observatoriodetaxas.tec.br/en/mcp](https://observatoriodetaxas.tec.br/en/mcp/?utm_source=github&utm_campaign=readme).
- **Registry and verification:** listed in the official MCP registry as
  `io.github.iosbilario/observatorio-de-taxas`, verified by
  [mcptry](https://mcptry.com/servers/io.github.iosbilario/observatorio-de-taxas)
  and by [Glama](https://glama.ai/mcp/connectors/io.github.iosbilario/observatorio-de-taxas),
  with ownership verified on both. The badges at the top of this README show
  live score and status.
- **Listings:** Observatório is listed in the Brazilian public API lists
  [apis-publicas-brasil](https://github.com/LuisGustavoDev/apis-publicas-brasil)
  and [APIs-PublicasBrasil](https://github.com/IF-TI/APIs-PublicasBrasil),
  under the economy category.
- **Cost:** R$ 0. Render Free on a workspace with no card; the service sleeps
  after 15 minutes idle and takes about 1 minute to wake up.

Architecture, security, deploy and publishing checklists:
[`servidor_mcp/README.md`](servidor_mcp/README.md) (in Portuguese).

## Interface

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/readme/observatorio-escuro.png">
    <img src="assets/readme/observatorio-claro.png" width="100%" alt="Screenshot of the Observatório de Taxas home page on 2026-11-24, light mode: headline Indicadores do Brasil, hoje, collection line with the commit, the questions What is the Selic today (13.75% a year, ■ 0.00 p.p. in the month), What is 12-month inflation (4.63%, ▲ +0.05 p.p. in the month) and What is the dollar today (R$ 5.8573, ▲ +R$ 0.4361 in the month), with mini charts, and the sidebar with calculators, guides and shortcuts.">
  </picture>
</p>
<p align="center"><sub>Home page on 2026-11-24, captured from the published site. GitHub shows the light or dark version according to your theme.</sub></p>

## Design: built with Refy Design

The Observatory interface uses [**Refy Design**](https://refy.design/), an
open source design system (Apache 2.0) created by
[Vinicius Coimbra](https://github.com/viniciuscoimbra). Refy brings together
React and TypeScript components, a native mobile package, ready templates and
a catalog AI agents query over MCP before building a screen. The whole theme
(color, font, radius, light and dark modes) lives in one token file.

The Observatory shows Refy in an unusual setting. The site is static HTML
generated by Python, with no React. Even so, the tokens alone were enough to
redesign the whole site, now at 1,064 URLs, including Refy's Vidro (glass)
theme applied in a single file:

- [`site/refy/tokens.css`](site/refy/tokens.css) is the token file from
  `@refy-design/web` 1.11.0, served by the site itself (the CSP stays
  `style-src 'self'`);
- [`site/tema.css`](site/tema.css) binds the page palette to the active
  theme tokens, and [`site/tema.js`](site/tema.js) switches light and dark
  modes and remembers the choice;
- the fonts (IBM Plex Serif, Manrope and Source Sans 3) come from the Refy
  package;
- the home page headline animation, word by word, follows the hero on
  [refy.design](https://refy.design/), done with CSS only and disabled for
  people who ask for less motion.

To learn more: [refy.design](https://refy.design/) ·
[code on GitHub](https://github.com/viniciuscoimbra/refy-design) (leave a ⭐) ·
[theme per file](https://refy.design/docs) ·
[story of an app built with Refy](https://lbptecnologia.com.br/blog/refy-design-meuconfere/) (in Portuguese).

## Curation credits

The December 2026 expansion, which took the Observatory from 27 to 48
series, started from the catalog curation of
[mcp-brasil-macro](https://github.com/schavarski-thais/mcp-brasil-macro)
by [Thaís Schavarski](https://github.com/schavarski-thais), published
under the MIT license. Every code was checked against the SGS before
being added, and the data remains that of the official sources, each
under its own license (see [LICENSE-DADOS.md](LICENSE-DADOS.md)).

## Architecture

```mermaid
flowchart TD
  A["config.yml<br/>tracked series"] --> B["SGS API<br/>Banco Central"]
  B --> C["scripts/fetch.py<br/>collect and merge"]
  B2["Olinda taxaJuros v2 service<br/>Banco Central"] --> C2["scripts/fetch_juros.py<br/>weekly collection, Wednesdays"]
  B3["ANP Fuel Price Survey<br/>(LPC)"] --> C3["scripts/fetch_combustiveis.py<br/>collection on Saturdays and Tuesdays"]
  C --> D[("data/<br/>versioned history and snapshots")]
  C2 --> D
  C3 --> D
  S["site/<br/>hand-written pages, CSS, JS, images"] --> E
  D --> E["build_site.py + Python generators<br/>adjustment, correction, indicators, credit rates,<br/>fuel prices, comparator, simulator, guides, news, sitemap"]
  E --> F["docs/<br/>build folder, not in Git"]
  F -- "deploy.yml" --> G["GitHub Pages<br/>observatoriodetaxas.tec.br"]
  G --> H["IndexNow<br/>changed URLs"]
  G -- "/data/*.json" --> I["servidor_mcp/<br/>Render Free"]
  I --> J["ChatGPT, Claude<br/>and other MCP clients"]
  M{{"GitHub Actions<br/>monitor.yml, hourly attempts"}} -.-> C
  M -. "commit + push" .-> D
  W{{"GitHub Actions<br/>taxas-juros.yml, Wednesdays"}} -.-> C2
  W -. "commit + push" .-> D
  X{{"GitHub Actions<br/>combustiveis.yml, Saturdays and Tuesdays"}} -.-> C3
  X -. "commit + push" .-> D
```

Five layers, with different roles:

| Layer | Where | What it is |
| --- | --- | --- |
| Official source | SGS API, the Olinda taxaJuros v2 service and the ANP LPC spreadsheets | The data as the official source distributes it. The Observatory does not change values. |
| Versioned history | `data/` | One file per series, merged by date at every collection, plus the snapshots from the other fronts (credit rates per institution, fuel prices, Focus, Tesouro Direto). This is the canonical storage. |
| Site source | `site/`, `partials/`, `scripts/` | Hand-written pages, CSS, JS, images and the generators for all other pages. |
| Built site | `docs/` | HTML pages, a copy of the JSON files and the sitemap. Not versioned: `deploy.yml` builds it and publishes to GitHub Pages after every collection and every push to `main`. |
| MCP server | `servidor_mcp/` | Reads the JSON the site publishes (10-minute cache) and answers assistants. It does not query SGS and keeps no state. |

**Git as a time history.** `monitor.yml` only commits when a file changes,
and `data/` files only change when SGS brings a new or revised value. So
`git log -- data/189_history.json` shows when each IGP-M point was collected
or revised, and a tag (`v1.4.0`, `v1.5.0`…) pins the state of every series on
a date.

**After publishing**, `indexnow.yml` notifies search engines only about the
URLs that changed, first checking that Pages already serves the new version
(active since 2026-11-13; see [`organic-discovery/INDEXNOW.md`](organic-discovery/INDEXNOW.md)).

## Data and methodology

| Index | Produced by | SGS series |
| --- | --- | --- |
| IPCA (monthly and 12 months) | IBGE | 433, 13522 |
| INPC | IBGE | 188 |
| Unemployment rate (PNAD Contínua) | IBGE | 24369 |
| IPCA-15 | IBGE | 7478 |
| IGP-M, IGP-DI | FGV IBRE | 189, 190 |
| CDI (annualized and accumulated in the month) | B3 | 4389, 4391 |
| Selic target, annualized Selic, Selic accumulated in the month | Banco Central | 432, 1178, 4390 |
| TR, savings (deposits up to 2012-05-03) | Banco Central | 226, 25 |
| USD/BRL and EUR/BRL exchange, IBC-Br | Banco Central | 1, 10813, 21619, 24363 |
| Savings (deposits from 2012-05-04), TJLP | Banco Central | 195, 256 |
| Credit: balance, average interest rate, default rate | Banco Central | 20539, 20714, 21082 |
| International reserves, public sector net debt | Banco Central | 13621, 4513 |
| National minimum wage, legal rate | Banco Central | 1619, 29543 |

The Banco Central's SGS distributes all these series, but the Banco Central
does not produce IPCA, IPCA-15, INPC, IGP-M, IGP-DI or CDI. Three fronts come
from other official sources, always with a versioned snapshot and a fallback
to the last good snapshot if the source goes down: the Focus bulletin from
the Banco Central's Expectations API, IPCA by region and group from IBGE's
SIDRA table 7060, and Tesouro Direto from the official Tesouro Transparente
file.

**Accumulated rates.** A period's accumulated rate is compounded, not added:

```
accumulated = (1 + i₁/100) × (1 + i₂/100) × … × (1 + iₙ/100) − 1
```

The 12-month adjustment uses the 12 monthly changes up to the reference month
([`acumulado`](scripts/build_pages.py) in `scripts/build_pages.py`). Correction
between dates applies the changes of the months after the start up to the end
([`fator_periodo`](scripts/build_correcao.py) in
`scripts/build_correcao.py`). The comparator compounds Selic, CDI and IPCA
month by month, and the simulator applies the CDI percentage to each business
day's DI rate ([`site/calculos.js`](site/calculos.js); methodology in
[`desenvolvimento/METODOLOGIA-FERRAMENTAS.md`](desenvolvimento/METODOLOGIA-FERRAMENTAS.md), in Portuguese).
The tests in [`tests/`](tests/) check the formula against the official
12-month IPCA series (SGS 13522) and make sure published values do not change
by accident.

## Running locally

Requires Python 3.12 or newer (the workflow uses 3.12). The calculation tool
tests also use Node.js, if installed.

```bash
git clone https://github.com/iosbilario/observatorio-taxas.git
cd observatorio-taxas
python -m venv .venv
source .venv/bin/activate                 # Windows: .venv\Scripts\activate
pip install --require-hashes -r requirements.txt
```

Make a full clone, without `--depth`: `build_site.py` reads the Git history. In a
shallow clone, run `git fetch --unshallow` first. The collectors are optional,
because `data/` is already in the repository; to just see the site, start at
`build_site.py`.

```bash
python scripts/backfill.py                # optional, once: history since 2015 (or: backfill.py 2019)
python scripts/fetch.py                   # collect new points into data/
python scripts/fetch_juros.py             # weekly collection of credit rates per institution (Olinda), into data/taxas_juros.json
python scripts/fetch_combustiveis.py      # fuel price collection (ANP) on Saturdays and Tuesdays, into data/combustiveis.json
python scripts/build_site.py              # builds the whole site into docs/, offline
python -m unittest discover -s tests -v   # tests
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open `http://127.0.0.1:8000`. Details of each script, the folder structure
and series configuration are in the [developer guide](desenvolvimento/GUIA.md)
(in Portuguese).

Local MCP server, reading the repository's `data/` (separate virtualenv):

```bash
python -m venv .venv-mcp && source .venv-mcp/bin/activate
pip install --require-hashes -r servidor_mcp/requirements.txt
python -m unittest discover -s servidor_mcp/tests -t . -v
OBS_MCP_DADOS=data uvicorn servidor_mcp.servidor:app --host 127.0.0.1 --port 8000
```

The endpoint is at `http://127.0.0.1:8000/mcp`. To check a published
endpoint: `python -m servidor_mcp.conferir_endpoint https://observatorio-taxas-mcp.onrender.com/mcp`.

## Automations

| Workflow | When it runs | What it does |
| --- | --- | --- |
| [`monitor.yml`](.github/workflows/monitor.yml) | Hourly attempts and on demand | Collects the series, the release calendar, Focus, Tesouro Direto and the repository stars, and commits only `data/` and `CHANGELOG.md`, if something changed or the check record is older than 6 hours. GitHub scheduling delays and drops runs, so an external trigger on cron-job.org fires the hourly attempt via workflow_dispatch, with the GitHub cron as backup and the check record in meta.json is the heartbeat the stale-collection warning reads. A 15-minute cap per run |
| [`taxas-juros.yml`](.github/workflows/taxas-juros.yml) | Wednesdays at 10:47 (Brasília) and on demand | Collects the credit interest rates per financial institution from the Banco Central's Olinda taxaJuros v2 service and updates the `data/taxas_juros.json` snapshot; `deploy.yml` builds the pages from it. A 15-minute cap per run |
| [`combustiveis.yml`](.github/workflows/combustiveis.yml) | Saturdays and Tuesdays at 10:37 (Brasília) and on demand | Collects prices from the ANP Fuel Price Survey, re-reading recent weeks to absorb the agency's corrections, and updates the `data/combustiveis.json` snapshot. A 10-minute cap per run |
| [`deploy.yml`](.github/workflows/deploy.yml) | On pushes to `main`, after every collection and on demand | Builds the site from scratch with `build_site.py`, checks the sitemap, the links and the main pages in a headless browser, and publishes it to GitHub Pages. If the build or the check fails, nothing is published and the live site stays as it was |
| [`validate.yml`](.github/workflows/validate.yml) | On pull requests | Builds the site with the same command as the deploy, checks that the build changed no tracked file, runs the site and MCP server tests, checks the sitemap and links of the built site and opens the main pages in a headless browser ([details, in Portuguese](desenvolvimento/GUIA.md#conferência-do-site-gerado)). It does not touch collection |
| [`indexnow.yml`](.github/workflows/indexnow.yml) | After `deploy.yml` and every 6 hours | Notifies search engines only about changed URLs, after deploy |
| [`mcp-acordado.yml`](.github/workflows/mcp-acordado.yml) | Every 5 minutes, by schedule | Calls the MCP server's `/health` so it does not sleep. GitHub can delay this schedule by hours, so the server sometimes takes about 1 minute to answer the first call |
| [`backlinks.yml`](.github/workflows/backlinks.yml) | Mondays at 08:23 (Brasília) and on demand | Collects who cites the Observatory from the Bing Webmaster API and writes `data/backlinks.json`, merging with the known domains record. A 10-minute cap per run |
| [`datasets-mensal.yml`](.github/workflows/datasets-mensal.yml) | 5th of each month at 11:17 (Brasília) and on demand | Builds the package with the site's public data and republishes it on Kaggle and Hugging Face; without the platform secrets it skips publishing with a warning. Details in [`desenvolvimento/DATASETS.md`](desenvolvimento/DATASETS.md) (in Portuguese) |

Render publishes the MCP server on its own (`render.yaml`) when a commit on
`main` changes `servidor_mcp/` or the calculation scripts.

Each run's status is on the [Actions](https://github.com/iosbilario/observatorio-taxas/actions) tab.

## How to contribute

- **Wrong data or imprecise label:** open an [issue](https://github.com/iosbilario/observatorio-taxas/issues)
  with the page URL, the series (SGS code) and the official source showing the correct value.
- **Site problem:** an [issue](https://github.com/iosbilario/observatorio-taxas/issues) with the address,
  the browser and what happened.
- **Code:** open a [pull request](https://github.com/iosbilario/observatorio-taxas/pulls).
  Change the source in `site/`, `scripts/` or `partials/` (`docs/` is generated
  and stays out of the commit; news photos and audio go in `site/noticias/<slug>/`), run `python scripts/build_site.py` and the
  tests. `validate.yml` checks this on the PR.
- **Series or tool idea:** say it in the
  [open discussion](https://github.com/iosbilario/observatorio-taxas/discussions/109),
  which asks exactly what is missing here. The [wiki](https://github.com/iosbilario/observatorio-taxas/wiki)
  sums up tools, data, licenses and how to cite.
- **Security:** see [`SECURITY.md`](SECURITY.md).

## Open dataset

The full collection of series, bank credit interest rates by institution and
ANP fuel prices is republished every month as a single open dataset, with
every series history in JSON and CSV, the series catalog and each source's
terms of use. To cite the dataset, use the concept DOIs, which always resolve
to the latest monthly version:

- **Zenodo:** [10.5281/zenodo.25758473](https://doi.org/10.5281/zenodo.25758473)
- **Figshare:** [10.6084/m9.figshare.35510752](https://doi.org/10.6084/m9.figshare.35510752) and the
  [collection](https://doi.org/10.6084/m9.figshare.c.8945494) that gathers the dataset and the analysis notebooks
- **Kaggle:** [observatorio-de-taxas](https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas)
- **Hugging Face:** [observatorio-de-taxas](https://huggingface.co/datasets/iosbilario/observatorio-de-taxas)

These DOIs belong to the dataset. The ones in the [Academic citation](#academic-citation)
section belong to the software, which is what [`CITATION.cff`](CITATION.cff) describes.

## How to cite and reuse

- **Citation:** GitHub's *Cite this repository* button, from [`CITATION.cff`](CITATION.cff).
  Also cite the index producer (IBGE, FGV IBRE, B3 or Banco Central).
- **Permanent reference to a data point:** use the version. E.g. monthly IGP-M as published in v1.4.0:
  [`blob/v1.4.0/data/189_history.json`](https://github.com/iosbilario/observatorio-taxas/blob/v1.4.0/data/189_history.json).
  The site URL (`/data/189_history.json`) is always the latest version.
- **Exact point in time:** every collection is a commit; the VAR receipt carries the commit it used.
- **Archiving (Zenodo):** each release is archived with its own DOI. The archived package holds only the software; the series stay in the repository and on the site. See [Academic citation](#academic-citation).

| What | License |
| --- | --- |
| Code | MIT ([`LICENSE`](LICENSE)) |
| Banco Central series and rates (SGS and Olinda) | ODbL 1.0, with attribution ([`LICENSE-DADOS.md`](LICENSE-DADOS.md)) |
| Fuel prices (ANP) | Free use with attribution, under Decree no. 8,777/2016 ([`LICENSE-DADOS.md`](LICENSE-DADOS.md)) |
| IPCA, IPCA-15, INPC, unemployment (IBGE), IGP-M, IGP-DI (FGV IBRE), CDI (B3) | Producers' terms; not relicensed ([`LICENSE-DADOS.md`](LICENSE-DADOS.md)) |
| Site texts | CC BY 4.0, with attribution |

## Academic citation

The Observatory is open source software, not a peer-reviewed paper. To cite
it, use the references below according to what your work needs to reproduce.

| What to cite | When to use | Where to get it |
| --- | --- | --- |
| **Version DOI** | A result that must be reproduced with the same code | v1.11.0: [10.5281/zenodo.25076309](https://doi.org/10.5281/zenodo.25076309). v1.10.0: [10.5281/zenodo.24593722](https://doi.org/10.5281/zenodo.24593722). v1.9.0: [10.5281/zenodo.24517515](https://doi.org/10.5281/zenodo.24517515). v1.8.0: [10.5281/zenodo.24208300](https://doi.org/10.5281/zenodo.24208300). v1.7.0: [10.5281/zenodo.24195784](https://doi.org/10.5281/zenodo.24195784). v1.6.0: [10.5281/zenodo.24151063](https://doi.org/10.5281/zenodo.24151063). Each new release gets its own |
| **Concept DOI** | A reference to the project in general, always at the latest version | [10.5281/zenodo.24151062](https://doi.org/10.5281/zenodo.24151062) |
| **Git commit** | The exact state of data and pages at a moment | `git log`, or the VAR receipt, which carries the commit it used |
| **Indicator reference date** | Which month or day of each series was used | The indicator page or `data/<codigo>_history.json` |

Also cite the producer of each index used (IBGE, FGV IBRE, B3 or Banco Central).

How to cite version v1.11.0 (APA, in Zenodo's format):

> Pereira, L. B. (2026). *Observatório de Taxas* (Version v1.11.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25076309

To cite the project without pinning a version, use the concept DOI
[10.5281/zenodo.24151062](https://doi.org/10.5281/zenodo.24151062). GitHub's
*Cite this repository* button uses [`CITATION.cff`](CITATION.cff). Zenodo
records: [zenodo.org/records/25076309](https://zenodo.org/records/25076309) (v1.11.0),
[zenodo.org/records/24593722](https://zenodo.org/records/24593722) (v1.10.0),
[zenodo.org/records/24517515](https://zenodo.org/records/24517515) (v1.9.0),
[zenodo.org/records/24208300](https://zenodo.org/records/24208300) (v1.8.0),
[zenodo.org/records/24195784](https://zenodo.org/records/24195784) (v1.7.0) and
[zenodo.org/records/24151063](https://zenodo.org/records/24151063) (v1.6.0).

The package archived on Zenodo holds only the software; each version's data
stays in the Git history. How to redo a version's results:
[`desenvolvimento/REPRODUCAO.md`](desenvolvimento/REPRODUCAO.md) (in Portuguese).
How archiving works and how to follow it: [`organic-discovery/ZENODO.md`](organic-discovery/ZENODO.md).

## Support the project

The Observatory is free and stays free. If it was useful to you, a voluntary
contribution helps maintain the collection, the infrastructure and the tools:
[observatoriodetaxas.tec.br/apoie](https://observatoriodetaxas.tec.br/apoie/?utm_source=github&utm_campaign=readme).

---

<sub>Observatório de Taxas · LBP Tecnologia · Informational content, not financial advice.</sub>
