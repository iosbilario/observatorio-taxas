# Guia do desenvolvedor

Detalhes operacionais do Observatório de Taxas. A visão geral está no
[README](../README.md); auditoria e regras de SEO, em
[`organic-discovery/`](../organic-discovery/).

## Sumário

- [Arquivos gerados em `data/`](#arquivos-gerados-em-data)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Pipeline de geração](#pipeline-de-geração)
- [Conferência do site gerado](#conferência-do-site-gerado)
- [Dataset aberto](#dataset-aberto)
- [Navegação do site](#navegação-do-site)
- [Configuração das séries](#configuração-das-séries)
- [Página inicial](#página-inicial)
- [SEO, sitemap e IndexNow](#seo-sitemap-e-indexnow)
- [CHANGELOG e resumo opcional por IA](#changelog-e-resumo-opcional-por-ia)
- [Página de apoio (Pix)](#página-de-apoio-pix)
- [Publicação no GitHub Pages](#publicação-no-github-pages)
- [Como voltar atrás](#como-voltar-atrás)
- [Google AdSense](ADSENSE.md) (documento à parte)
- [Reprodução de uma versão](REPRODUCAO.md) (documento à parte)
- [Zenodo e DOI](../organic-discovery/ZENODO.md) (documento à parte)

## Arquivos gerados em `data/`

A cada coleta, `scripts/fetch.py` produz (chaves ordenadas, UTF-8, indentado,
para `git diff` limpo):

| Arquivo | Conteúdo |
| --- | --- |
| `data/<codigo>.json` | Último ponto bruto da série (`data`, `valor`, `codigo`, `nome`). |
| `data/<codigo>_history.json` | Série temporal acumulada: lista de `{data, valor}` por data de referência do SGS, ordenada. Fundida por data (sem duplicar) a cada coleta. |
| `data/series.json` | Manifesto (`codigo`, `nome`, `grupo`, `valor_atual`, `data_referencia`, `ultima_mudanca`, `pontos`) consumido pelas páginas. |
| `data/taxas_juros.json` | Retrato semanal das taxas de juros de crédito por instituição (serviço Olinda taxaJuros v2 do Banco Central), gravado por `scripts/fetch_juros.py` na coleta das quartas. Não é série do SGS: tem `fonte`, `coletado_em` e a lista de modalidades com as instituições de cada janela. |
| `data/combustiveis.json` | Retrato dos preços de combustíveis do Levantamento de Preços de Combustíveis da ANP, gravado por `scripts/fetch_combustiveis.py` aos sábados e terças, relendo as semanas recentes. Tem `fonte`, `coletado_em`, as semanas guardadas e o histórico mensal desde 2001. |
| `data/meta.json` | Instante da última coleta com mudança (`gerado_em_fmt`, ex.: `15/06/2026 às 15:06`), em horário de Brasília. Gravado só quando há mudança de dados, para o job ser idempotente. |
| KV privado da admin | Estatísticas de acesso e backlinks (`scripts/fetch_stats.py` e `scripts/fetch_backlinks.py` gravam via Worker, nada no repositório público desde 17/12/2026). |
| `data/sitemap_lastmod.json` | Impressão digital do conteúdo de cada URL e data da última mudança (mantido por `scripts/render_index.py`). |
| `CHANGELOG.md` | Uma linha por mudança detectada: `[timestamp] <nome>: <antigo> -> <novo>`, seguida de uma frase-resumo em PT-BR. |

O site não lê `data/` direto: o `scripts/build_site.py` copia para `docs/data/`
os arquivos da lista `ESPELHADOS` e gera ali os que só existem no site (CSV,
`busca.json`, `versao.json`, `versoes/`, `regras.json`, `ptax.json`). `docs/` é
a pasta de build, fora do Git.

## Estrutura do repositório

```
observatorio-taxas/
├── .github/workflows/
│   ├── monitor.yml          # tentativas de hora em hora, teto de 15 min: coleta → commit de data/
│   ├── deploy.yml           # gera o site e publica no Pages (push na main e fim de cada coleta)
│   ├── validate.yml         # em pull request: gera o site e roda os testes (não toca na coleta)
│   ├── indexnow.yml         # avisa buscadores das URLs alteradas, após o deploy
│   ├── taxas-juros.yml      # coleta semanal (quartas), teto de 15 min: taxas de juros por instituição, do Olinda
│   ├── combustiveis.yml     # coleta aos sábados e terças, teto de 10 min: preços de combustíveis, da ANP
│   ├── mcp-acordado.yml     # a cada 5 minutos: chama o /health do servidor MCP para ele não dormir
│   ├── backlinks.yml        # coleta semanal (segundas), teto de 10 min: quem cita o Observatório, via Bing Webmaster
│   └── datasets-mensal.yml  # mensal (dia 5): republica o pacote de dados no Kaggle e no Hugging Face
├── .github/FUNDING.yml      # botão Sponsor → /apoie/
├── config.yml               # séries monitoradas, GoatCounter, IndexNow
├── data/                    # armazenamento canônico, versionado
├── scripts/
│   ├── build_site.py        # gera o site inteiro em docs/ (usado pelo deploy.yml)
│   ├── fetch.py             # coletor SGS + resumo grátis das mudanças
│   ├── backfill.py          # carga histórica (desde 2015, ou um ano informado)
│   ├── build_pages.py       # 522 páginas /reajuste/<indice>-<mes>-<ano>/ + hub
│   ├── build_correcao.py    # /correcao/ + uma página por índice
│   ├── render_index.py      # boletim do dia na landing + sitemap (único escritor)
│   ├── sync_nav.py          # replica o header em todas as páginas
│   ├── csp_hashes.py        # hashes sha256 dos scripts inline na CSP
│   ├── build_og.py          # card social (og-image.png) com os números do dia
│   ├── fetch_stats.py       # estatísticas do GoatCounter (opcional)
│   ├── indexnow.py          # aviso IndexNow só das URLs que mudaram
│   ├── fontes.py            # procedência dos índices (IBGE, FGV IBRE, BCB)
│   ├── pix.py               # código Pix da /apoie/ e validação EMV/CRC16
│   ├── gerar_qr_pix.py      # regenera site/apoie/pix-qr.svg (exige segno)
│   ├── seo_audit.py         # auditoria do HTML como um robô sem JS o recebe
│   ├── diff_summary.py      # opcional e pago: resumo via API da Anthropic
│   ├── radar_fixtures.py    # dados de exemplo do Radar (página interna)
│   ├── export_datasets.py   # monta o pacote de dataset (Kaggle/Hugging Face) de docs/data/
│   └── publicar_datasets.py # publica o pacote onde houver secret (ver DATASETS.md)
├── partials/nav.html        # header canônico, replicado pelo build em todas as páginas
├── site/                    # fonte do site, copiada para docs/ no build
│   ├── index.html           # página inicial (marcadores vazios)
│   ├── rebobinar.html, var.html, retransmissora.html, embed.html
│   ├── apoie/, sobre/, selos/, termos/...   # páginas mantidas à mão
│   ├── noticias/            # fotos e áudios (o HTML sai do build_noticias.py)
│   ├── radar/, admin/       # internos (noindex; admin também em Disallow)
│   ├── *.css, *.js, fonts/, llms.txt, robots.txt
│   └── <chave>.txt          # arquivo de verificação do IndexNow
├── docs/                    # pasta de build: gerada, no .gitignore
├── tests/                   # testes (unittest, stdlib)
├── organic-discovery/       # auditoria SEO/GEO, diretrizes, IndexNow
├── assets/                  # fontes OFL e imagens do README (não publicados)
├── CITATION.cff, LICENSE, LICENSE-DADOS.md
└── requirements.in / requirements.txt   # lock com hashes (requests, pyyaml, pillow)
```

## Pipeline de geração

```bash
python scripts/build_site.py      # gera o site inteiro em docs/
python -m http.server 8000 --bind 127.0.0.1 --directory docs   # para ver em http://127.0.0.1:8000
```

É o mesmo comando do `deploy.yml` e do `validate.yml`. Ele apaga `docs/`, copia
`site/`, espelha os JSON públicos de `data/` e roda os geradores na ordem da
lista `PASSOS`. Não acessa a rede, não altera arquivo versionado e exige o
histórico completo do Git (num clone raso, `git fetch --unshallow`). Um gerador novo entra nessa lista, antes de
`sync_nav.py`. Página nova mantida à mão entra em `site/`. Foto e áudio de notícia
entram em `site/noticias/<slug>/`, e o texto fica em `scripts/build_noticias.py`.

No `monitor.yml` a ordem é: coleta, commit de `data/`,
`build_site.py --gravar-estado` e um segundo commit de `data/`. A opção mantém o
que o build descobre e precisa ser guardado: datas do sitemap, commit da coleta
em `mudancas.json` e registros novos de divulgação. O `deploy.yml` roda quando o
monitor termina e publica a partir desses commits.

Conferências que não escrevem nada (úteis antes de um PR):

```bash
python scripts/sync_nav.py --conferir
python scripts/csp_hashes.py --conferir
python -m unittest discover -s tests -v
python scripts/seo_audit.py
```

## Conferência do site gerado

Duas conferências rodam sobre o `docs/` gerado, no PR (`validate.yml`) e no
`deploy.yml` antes de empacotar. Se uma delas falhar no deploy, nada é
publicado e o site no ar continua sendo o anterior. Elas automatizam a QA
manual feita depois da migração de 31/12/2026.

**`scripts/verificar_site.py`** (só biblioteca padrão, sem rede, ~7 s):

- cada URL do `sitemap.xml` existe como arquivo no build, sem URL repetida;
- nenhum `href`/`src`/`srcset` interno aponta para arquivo que não existe,
  e toda âncora (`/pagina/#id`) existe na página de destino;
- nenhum `url(...)` dos CSS está quebrado;
- todo caminho literal de `/data/` citado em JS ou HTML existe em `docs/data/`.

No PR ela roda dentro da suíte de testes (`tests/test_verificar_site.py`).

**`scripts/smoke_navegador.py`** (Playwright + Chromium headless, ~15 s):
abre as páginas principais (capa, indicador, embed, Retransmissora,
Rebobinador, VAR, `/mcp/`, `/historico/`, `/combustiveis/` e duas páginas em
inglês) e reprova quando aparece:

- erro de console ou exceção de JavaScript;
- pedido ao próprio site com resposta 4xx/5xx (um `fetch` de `/data/` montado
  em tempo de execução, por exemplo);
- rolagem lateral no celular (390 px), no embed na largura de celular (320 px)
  e no embed na altura mínima que a Retransmissora aceita (220 px), ou o
  gráfico do embed sem aparecer;
- a busca do cabeçalho sem resultado para "selic".

O site é servido de `docs/` num servidor local. Pedido ao domínio de produção
é atendido com o arquivo local e qualquer outro domínio é bloqueado, então o
teste não depende de rede nem de terceiro. Cenário que falha é repetido uma
vez e só reprova se falhar de novo; passar na segunda vira aviso no log. Ele
não confere texto: erro de redação continua com os testes de cada página.
Para incluir uma página, acrescente um `Cenario` na lista `CENARIOS`.

Para rodar localmente (ambiente separado, porque o lock do site não traz o
Playwright):

```bash
python scripts/verificar_site.py
python -m venv .venv-navegador && source .venv-navegador/bin/activate
pip install --require-hashes -r requirements-navegador.txt
python -m playwright install --only-shell chromium
python scripts/smoke_navegador.py
```

O lock `requirements-navegador.txt` sai de
`pip-compile --generate-hashes --no-annotate --strip-extras requirements-navegador.in`,
e o Dependabot o alcança pela entrada da raiz.

## Dataset aberto

O pacote que `export_datasets.py` monta sai todo mês no Kaggle e no Hugging
Face pelo `datasets-mensal.yml`. A rodada de dezembro de 2026 foi também
depositada à mão no Zenodo e no Figshare, fora do workflow. Os DOIs de
conceito do dataset, que resolvem sempre para a versão mensal mais recente:

- Zenodo: [10.5281/zenodo.25758473](https://doi.org/10.5281/zenodo.25758473)
- Figshare: [10.6084/m9.figshare.35510752](https://doi.org/10.6084/m9.figshare.35510752) (dataset) e
  [10.6084/m9.figshare.c.8945494](https://doi.org/10.6084/m9.figshare.c.8945494) (coleção com os notebooks)

Esses DOIs são do dataset, não do software: os DOIs do `CITATION.cff` e da
seção de citação do README são do registro do software no Zenodo. O depósito
no Mendeley Data está em moderação e sem DOI ativo, por isso ainda não entra
na documentação nem no site.

## Navegação do site

O header é HTML estático dentro de cada página, nunca injetado por
JavaScript: o menu funciona com JS desligado, com o site aberto do disco
(`file://`) e para robôs que não executam JS.

A fonte da verdade é [`partials/nav.html`](../partials/nav.html), fora de
`site/` porque tudo em `site/` é copiado para o ar. Ele é replicado em cada página
entre os marcadores `nav:start` e `nav:end` por `python scripts/sync_nav.py`,
que ajusta por página o prefixo relativo dos links (`../`), o item ativo
(`aria-current="page"`), a classe `tema-radar` nas páginas do Radar e o
`<link>` para `nav.css`. É idempotente.

- **Página nova:** basta rodar o script; ele insere os marcadores logo depois do skip link.
- **Não edite o header dentro das páginas:** a próxima sincronização desfaz. Edite o partial.
- O passo roda depois de `build_pages.py` e `build_correcao.py`, que reescrevem as páginas de reajuste e correção a cada coleta.
- Ficam de fora, de propósito, `site/embed.html` (iframe em sites de terceiros) e `site/admin/index.html` (painel interno).

## Configuração das séries

Edite `config.yml` para ajustar ou ampliar as séries. Valide os códigos no
[SGS](https://www3.bcb.gov.br/sgspub/).

A API do SGS é pública e retorna `[{"data": "dd/mm/aaaa", "valor": "x"}]`.
`base_url` é a base sem sufixo; o código monta `/dados/ultimos/N` (coleta) ou
`?dataInicial=&dataFinal=` (backfill). O `backfill.py` busca desde 01/01/2015
por padrão (`python scripts/backfill.py 2019` busca desde 2019), em janelas,
e reduz o alcance de séries diárias que deixariam o JSON grande demais.

## Página inicial

`site/index.html` é escrita à mão, com os marcadores vazios. No build, o
`render_index.py` preenche na cópia em `docs/` só o que fica entre eles
(`boletim`, `var`, `rebobinar`...), então os números aparecem no
HTML sem JavaScript:

- **Boletim do dia:** Selic, IPCA 12 meses, dólar, IGP-M no mês e desemprego, com variação no mês, data de referência e minigráfico desenhado em SVG.
- **Rebobinar:** fita dos últimos 6 meses e a manchete do mês.
- **VAR:** um recibo de exemplo (IPCA 2019–2022 contra 2023–hoje).
- **Reajuste**, **Retransmissora** (carrossel de 7 séries com o código de incorporação) e o bloco **Para redações e newsletters**.

Todos os valores vindos da API passam por escape de HTML (`esc()`) antes de
entrar na página. A landing e o embed usam CSP com hashes por script
(`csp_hashes.py`), sem `'unsafe-inline'` no `script-src`.

## SEO, sitemap e IndexNow

- Cada página tem `title`, `description`, `canonical`, Open Graph e, onde há
  correspondência com o conteúdo visível, JSON-LD (`WebSite`, `Organization`,
  `Dataset`, `FAQPage`, `BreadcrumbList`).
- `site/robots.txt` e o `sitemap.xml` gerado no build.
- O sitemap é escrito só por `render_index.py`, com `lastmod` por conteúdo
  (`data/sitemap_lastmod.json`).
- O IndexNow (`scripts/indexnow.py` + `.github/workflows/indexnow.yml`) avisa
  só as URLs novas, alteradas ou removidas, depois de conferir que o Pages já
  serve a versão nova. A primeira execução é manual; detalhes em
  [`organic-discovery/INDEXNOW.md`](../organic-discovery/INDEXNOW.md).
- Envie o sitemap no [Google Search Console](https://search.google.com/search-console)
  e no [Bing Webmaster Tools](https://www.bing.com/webmasters):
  `https://observatoriodetaxas.tec.br/sitemap.xml`.

## CHANGELOG e resumo opcional por IA

Ao detectar uma mudança, o `fetch.py` anexa ao `CHANGELOG.md` uma frase em
PT-BR gerada localmente, em Python puro, sem API e sem custo:

```
[2026-06-15 ...] Câmbio USD/BRL - venda: 5.0827 -> 5.0430
    ↳ Câmbio USD/BRL - venda: caiu de 5,0827 para 5,043.
```

### Opcional e pago: resumo via API da Anthropic (`diff_summary.py`)

Desligado por padrão. O `fetch.py` só tenta usar se a variável
`ANTHROPIC_API_KEY` existir; sem ela, usa o resumo grátis acima.

```bash
pip install anthropic
export ANTHROPIC_API_KEY="..."
python scripts/diff_summary.py "Meta Selic (% a.a.): 13.75 -> 14.50"
```

No workflow, cadastre o secret `ANTHROPIC_API_KEY` (`gh secret set
ANTHROPIC_API_KEY` ou *Settings → Secrets*); o `monitor.yml` instala
`anthropic` e injeta a chave só quando o secret existe.

> Nunca comite a chave nem a cole em chats ou arquivos versionados; o
> `.gitignore` já bloqueia `.env`. Se uma chave vazar, revogue-a no console da
> Anthropic e gere outra.

## Página de apoio (Pix)

`site/apoie/` é estática. O código Pix fica em `scripts/pix.py` e é validado
(estrutura EMV, QR estático, sem valor fixo, CRC16) pelos testes. Para trocar:
gere um novo código no banco, cole em `scripts/pix.py` e no campo da página,
rode `python scripts/gerar_qr_pix.py` (exige `segno`) e
`python -m unittest tests.test_apoie`. O QR estático depende de a chave Pix e
a conta continuarem ativas.

## Publicação no GitHub Pages

1. **Settings → Actions → General → Workflow permissions:** *Read and write permissions*, para o `monitor.yml` commitar os snapshots com o `GITHUB_TOKEN`.
2. **Settings → Pages → Source:** *GitHub Actions*. O `deploy.yml` gera `docs/` e publica; se a geração falhar, o site no ar continua sendo o anterior.
3. Domínio próprio em **Settings → Pages → Custom domain** (`observatoriodetaxas.tec.br`). Com a publicação por Actions, o GitHub não usa o arquivo `CNAME`.
4. Rode o workflow uma vez (**Actions → monitor → Run workflow**) para gravar os primeiros JSONs em `data/`. O `deploy.yml` roda em seguida e publica o site. Depois as tentativas de coleta rodam de hora em hora, disparadas por um gatilho externo no cron-job.org via workflow_dispatch, com o cron do GitHub como reserva.

## Como voltar atrás

**Uma publicação ruim precisa sair do ar já:** em **Actions → rollback → Run
workflow**, informe o ID do run do `deploy` com a última geração boa. O
`deploy.yml` guarda o site de cada publicação no artefato `site-publicado`
daquele run, por 90 dias, e o rollback baixa esse artefato e republica
exatamente aquela geração, sem gerar o site de novo. Depois corrija a causa
na `main`, senão o próximo deploy traz o problema de volta.

**Um PR deixou o site errado:** reverta o merge na `main`. O push da reversão
dispara o `deploy.yml`, que gera e publica o site sem a mudança.

**O deploy falhou:** o site no ar continua sendo o anterior. Corrija a causa e,
se não houver commit novo, rode de novo em **Actions → deploy → Run workflow**.

**Voltar a publicar pela pasta `/docs` da `main`**, como até a v1.32.0. Só faz
sentido logo depois da migração (PR #325), porque a reversão conflita cada vez
mais com o que entrar depois:

1. Desative o monitor (**Actions → monitor → Disable workflow**).
2. Reverta o merge do #325 (`git revert -m 1 475e67c40a`), num PR.
3. Só depois do merge da reversão, volte **Settings → Pages → Source** para
   *Deploy from a branch*, `main`, `/docs`. Antes dela a pasta não existe na `main`.
4. Reative o monitor e rode uma vez, para atualizar as páginas.
