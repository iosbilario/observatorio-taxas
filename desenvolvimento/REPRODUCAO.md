# Reprodução

Dois processos diferentes, que **não** produzem necessariamente o mesmo
resultado:

- **Reprodução histórica:** usar uma versão do código e os dados como estavam
  naquela versão para refazer as páginas e os cálculos publicados.
- **Atualização de dados:** consultar o SGS de novo, o que traz pontos
  publicados depois da release e eventuais revisões de valores antigos.

## Ambiente

| Item | Valor |
| --- | --- |
| Python | 3.12 (versão usada pelos workflows); testado também em 3.13 |
| Dependências | `requirements.txt` (lock com hashes: `requests`, `pyyaml`, `pillow` e dependências transitivas), gerado de `requirements.in` |
| Sistema | Qualquer um com Python e Git; os workflows rodam em `ubuntu-latest` |
| Rede | Só para a atualização de dados (API do SGS) e para o teste ao vivo opcional |

```bash
git clone https://github.com/iosbilario/observatorio-taxas.git
cd observatorio-taxas
python3.12 -m venv .venv
source .venv/bin/activate
pip install --require-hashes -r requirements.txt
```

## Configuração das séries

As séries ficam em [`config.yml`](../config.yml) (código SGS, nome e grupo).
A URL da API é `base_url`; `fetch.py` busca `/dados/ultimos/N` e
`backfill.py` busca por intervalo de datas.

## Reprodução histórica

O pacote arquivado no Zenodo contém só o código (ver
[`organic-discovery/ZENODO.md`](../organic-discovery/ZENODO.md)). Os dados de
cada versão estão no histórico Git do repositório:

```bash
git checkout v1.25.0                    # código e data/ exatamente como na tag (ou v1.11.0, v1.10.0, v1.9.0)
python scripts/build_pages.py           # páginas de reajuste
python scripts/build_correcao.py        # páginas de correção
python scripts/build_indicadores.py     # /indicadores/ (a partir da v1.8.0)
python scripts/build_ferramentas.py     # comparador e simulador (a partir da v1.8.0)
python scripts/build_guias.py           # /guias/ (a partir da v1.9.0)
python scripts/build_noticias.py        # /noticias/ e /noticias/feed.xml
python scripts/build_evolucao.py        # /reajuste/evolucao/ (a partir da v1.10.0)
python scripts/build_mudancas.py        # /mudancas/ (a partir da v1.10.0)
python scripts/build_divulgacoes.py     # /divulgacoes/ e feed.xml (a partir da v1.10.0)
python scripts/build_calendario.py      # /calendario/ (a partir da v1.10.0)
python scripts/build_historico.py       # /historico/ (a partir da v1.10.0)
python scripts/render_index.py          # página inicial + sitemap
python scripts/sync_nav.py
python scripts/adsense.py
python scripts/csp_hashes.py
python -m unittest discover -s tests -v
git status --short                      # só docs/index.html muda (hash do commit no carimbo)
```

Não rode `fetch.py` nem `backfill.py` nesse caso: eles buscariam dados novos.

## Narração das notícias ("Ouvir esta notícia")

Notícia nova nasce com a narração em áudio, gerada na publicação e
versionada junto da página:

1. Adapte o texto do artigo para fala num roteiro de uma voz só:
   números, valores e siglas por extenso, do jeito que se lê em voz alta
   (por exemplo, "10,9 trilhões de reais" vira "dez vírgula nove
   trilhões de reais" e "PAF" vira "P A F"), sem mudar nenhum fato nem
   número. Legenda de foto, legenda do gráfico e a lista de fontes não
   entram na narração; o fechamento avisa que as fontes estão na página.
2. Gere o MP3 com a voz fixa do narrador das notícias (a mesma voz
   masculina do podcast, pt-BR) e confira a duração em segundos.
   Recodifique para mono a 48 kbps, que é o arquivo que vai ao ar:
   `ffmpeg -i narracao.mp3 -ac 1 -ar 44100 -b:a 48k audio.mp3`.
3. Salve o arquivo como `audio.mp3` na pasta da notícia em
   `docs/noticias/<slug>/` e preencha no artigo, em
   `scripts/build_noticias.py`, os campos `audio` (nome do arquivo) e
   `audio_segundos` (duração medida). Regenere com
   `python scripts/build_noticias.py` e o restante do pipeline.
4. Sem os campos `audio` e `audio_segundos`, a notícia sai sem player,
   sem o script do contador e sem buraco na página. Notícia antiga só
   ganha narração quando o áudio dela for gerado e os campos forem
   preenchidos, no mesmo esquema.

O player aparece no topo do artigo, logo depois do título e dos
metadados, com `<audio controls preload="none">`: nada baixa antes do
play. A duração aparece ao lado do player e no JSON-LD da notícia
(`AudioObject`). À esquerda do título vai a foto redonda do autor,
como no player do UOL: é a foto pública do perfil dele no GitHub,
baixada e guardada no repositório em `docs/noticias/foto-autor.jpg`
(96×96, exibida a 44px), sem hotlink; se ele trocar a foto no GitHub,
baixe a nova e substitua o arquivo. Ao lado do título vai o símbolo
universal de acessibilidade em SVG inline, pequeno (19px), no azul do
símbolo (token próprio do componente, `--ouvir-azul`, com variante
clara no tema escuro): ele marca que a narração é um recurso de
acessibilidade com voz sintetizada, e não a voz do autor da foto. O
ícone é decorativo para tecnologia assistiva (`aria-hidden`), a
dica visual é o atributo `title` do próprio SVG (um elemento
`<title>` filho vazaria para o título da página na auditoria de
SEO, que concatena todo `<title>` do documento) e o significado
vai num span visualmente oculto junto dele ("Recurso de
acessibilidade, narração por voz sintetizada"). No canto direito da linha do
player fica a pílula
única de velocidade, mostrando a taxa atual (padrão 1×): tocar nela
abre um menu suspenso compacto com as taxas (0,5×, 0,75×, 1×, 1,25×,
1,5×, 1,75× e 2×), no padrão do player do UOL que o Leandro escolheu
como referência. Escolher uma opção fecha o menu, troca o rótulo da
pílula e aplica a taxa; tocar fora do cartão ou apertar Escape também
fecha. Pílula e menu são de vidro, nos tokens do cartão, e a opção
atual ganha destaque em dourado suave com o token próprio do
componente (`--ouvir-ouro`): o `--carimbo` das páginas é reapontado
pelo tema Vidro para o azul de destaque, então usar `var(--carimbo)`
pintaria o destaque de azul. O `docs/ouvir.js` liga o menu ao
`playbackRate` do áudio. A taxa escolhida é reaplicada a cada começo
de reprodução (eventos `play`, `playing` e `loadedmetadata`) e vira
o `defaultPlaybackRate` do elemento: sem isso o Safari do iPhone,
que cria o motor de mídia na hora do play e começa em 1x, descarta
a velocidade escolhida antes do play. Foi o defeito da primeira
versão do controle, um `<select>` nativo que só aplicava a taxa no
`change` e ainda destoava do cartão. A segunda versão, uma fileira
de pílulas, também foi reprovada: a regra genérica de `button` da
base das páginas (`width:100%`, `margin-top:14px`) vazava para as
pílulas, que não declaravam `width:auto` nem `margin:0`, e elas
empilhavam em largura total com a ativa em azul. Por isso os botões
do controle atual declaram largura e margem explicitamente, e os
testes guardam esse contrato. A bancada `tests/ouvir_harness.js`,
chamada por `tests/test_noticias.py`, trava o comportamento do
menu e da taxa.

### Contador de reproduções

O primeiro play de cada carregamento de página é contado por
`docs/ouvir.js` (que só entra nas páginas com áudio) num pedido
fire-and-forget ao Worker público das reações, na rota
`POST https://reacoes.observatoriodetaxas.tec.br/audio`, que soma a
chave `audio:<slug>` no mesmo KV das reações. Se o contador estiver
fora, a reprodução segue normal: nada na página espera por ele. O
total por notícia aparece só na admin privada
(`admin.observatoriodetaxas.tec.br`), no cartão "Notícias mais
engajadas", junto das reações, atrás do login. Nada de contagem
aparece publicamente na página da notícia.

- **Data de referência dos dados:** `data/meta.json` (`gerado_em`) registra a
  última coleta com mudança; cada `data/<codigo>_history.json` traz a data de
  referência de cada ponto (dia 1 do mês, para os índices mensais).
- **Ponto exato no tempo:** qualquer commit serve; `git log -- data/189_history.json`
  mostra quando cada ponto do IGP-M entrou ou foi revisado.
- **Verificação:** o workflow `validate.yml` confere, em todo PR, que regenerar
  as páginas a partir de `data/` reproduz o que está commitado.

## Recibos do VAR

Cada recibo do VAR da Economia leva no link o commit dos dados (`?sha=`). O
VAR carrega as séries **daquele** commit em
`raw.githubusercontent.com/iosbilario/observatorio-taxas/<sha>/docs/data/`, então
um recibo aberto meses depois refaz a conta com os mesmos números, mesmo que o
produtor tenha revisado algum mês.

- **Recibo novo:** o VAR lê `docs/data/versao.json`, que o `monitor.yml` grava
  depois de cada coleta com o commit dos dados servidos
  ([`scripts/versao_dados.py`](../scripts/versao_dados.py)), carrega as séries
  desse commit e grava o mesmo hash no recibo. Se o GitHub não responder, o
  recibo sai com os dados do próprio site e sem commit ("dados ao vivo").
- **Link com `?sha=`:** só aquela versão. Se ela não carregar, a página avisa e
  oferece conferir a mesma afirmação com os dados atuais; nunca troca de versão
  sozinha. Links antigos sem `sha` abrem com a versão publicada hoje.
- **Limitação:** o link fixa os dados, não o código. A regra de cálculo é a do
  VAR publicado ([`docs/var-nucleo.js`](../docs/var-nucleo.js), função
  `metrica`); o projeto não versiona a regra à parte.
- **Teste:** `tests/test_var_versao.py` monta duas versões de uma série num
  repositório temporário (a segunda revisa uma competência antiga) e confere
  que o recibo da primeira continua dando o resultado original.

## Divulgações (leituras permanentes e RSS)

Cada nova competência de uma série acompanhada (hoje o IPCA) ganha uma leitura
permanente em `/divulgacoes/<serie>/<competencia>/`, que também é um item do
`/feed.xml` (RSS 2.0).

- **Arquivo durável:** `data/publicacoes.json` (espelho em `docs/data/`), mantido
  por [`scripts/build_divulgacoes.py`](../scripts/build_divulgacoes.py). Só
  cresce. Cada registro guarda a leitura inteira: números, tabela, texto, regra
  (`leitura-mensal-v1`) e versão dos dados. A página e o item do RSS são gerados
  só do registro, então não mudam quando os dados são revisados ou a regra muda.
- **Por que não `mudancas.json`:** ele guarda só as 30 coletas mais recentes.
  Entra apenas para saber quando o Observatório identificou a competência.
- **Eventos:** competência nova vira um registro (`ipca-2026-10`); nova coleta
  com os mesmos valores não muda nada; uma entrada da conta que muda vira um
  registro novo (`ipca-2026-10-r1`, `-r2`…), com valores anterior e revisado e
  as duas versões dos dados. Uma carga histórica só registra a competência mais
  recente de cada série.
- **Versão dos dados sem SHA futuro:** o registro nasce no passo da versão dos
  dados do `monitor.yml` (`build_divulgacoes.py --registrar`), depois do commit
  da coleta, quando o commit existe e está em `versao.json`. Antes de registrar,
  o script confere com `git diff` que os arquivos das séries são os desse commit.
- **Datas:** competência (mês do índice), identificado em (coleta que trouxe o
  dado) e registrado em (data do commit dos dados). A data oficial de divulgação
  do IBGE não está no SGS e fica como "não informada".
- **Teste:** `tests/test_divulgacoes.py`.
- **CDI e PTAX (Entrega 2):** o CDI registra uma leitura por competência mensal
  fechada (`cdi-2026-10`: 12 meses do CDI mensal, SGS 4391, contra o IPCA nas
  mesmas competências, taxa real = (1 + CDI) ÷ (1 + IPCA) − 1). A PTAX registra o
  fechamento semanal (`dolar-2026-W47`: última cotação da semana encerrada contra
  a última da semana anterior; semana encerrada = hoje já no sábado dela, com
  "hoje" = data do commit dos dados, para a leitura não depender da hora em que o
  script roda). A ficha da PTAX acompanha também a variação diária e mostra a
  semana em andamento como parcial; o parcial não entra no registro nem no RSS.
  Teste: `tests/test_leituras_cdi_ptax.py`.
- **Acompanhar e citar (Entrega 3):** cada leitura oferece "Acompanhar este
  indicador" (a ficha em `/indicadores/<slug>/#leitura`, que recalcula a cada
  coleta) e "Citar esta análise" (o registro em `/divulgacoes/…/`). Decisão: a
  citação aponta para o resultado já produzido, guardado no registro com a
  memória de cálculo, e não para "dados do commit X refeitos pela regra de
  hoje". Assim uma regra nova ou um dado revisado não muda uma citação antiga, e
  o site não precisa guardar versões antigas do código. Cada registro tem
  `dados.csv` (separador `;`, com série, recorte, transformação, unidade, versão
  e regra no topo) e `grafico.svg` (com fonte, versão e regra no próprio arquivo),
  gerados só do registro. Um endereço de análise que não existe cai no
  `docs/404.html`, que diz que aquela versão não está disponível e dá um link
  separado para a visão atual, sem redirecionar. Teste: `tests/test_citar.py`.

## Reprodução dos cálculos

| Cálculo | Fórmula | Código | Teste |
| --- | --- | --- | --- |
| Acumulado de 12 meses e fator de reajuste | (1 + i₁/100) × … × (1 + i₁₂/100) − 1 | `acumulado()` em [`scripts/build_pages.py`](../scripts/build_pages.py) | `test_acumulado_composto_valor_conhecido`, `test_acumulado_ipca_bate_com_serie_oficial_13522` |
| Correção entre datas | produto das variações dos meses posteriores ao inicial até o final | `fator_periodo()` em [`scripts/build_correcao.py`](../scripts/build_correcao.py) | `test_correcao_12_meses_igual_ao_reajuste_do_ultimo_mes` |
| Valores publicados | — | páginas em `docs/reajuste/` e `docs/correcao/` | `test_valores_publicados_iguais_a_linha_de_base` |

Exemplo verificável nas tags v1.6.0, v1.7.0, v1.8.0, v1.9.0, v1.10.0 e v1.11.0: IGP-M acumulado de agosto de 2025 a julho
de 2026 = 2,77% (fator 1,027722), em `docs/reajuste/igpm-julho-2026/`.

## Atualização de dados

```bash
python scripts/backfill.py              # opcional: histórico desde 2015 (ou: backfill.py 2019)
python scripts/fetch.py                 # pontos novos
```

Depois, o mesmo pipeline da seção anterior. Diferenças esperadas em relação à
release:

- pontos publicados depois da data da release;
- revisões feitas pelo produtor ou pelo SGS em valores antigos;
- séries diárias muito longas podem ter o alcance reduzido pelo `backfill.py`
  para caber no site estático;
- falha ou indisponibilidade da API do SGS no momento da consulta.

## Limitações

- O Observatório não publica data de divulgação oficial dos índices; registra
  a data de referência e o momento da coleta.
- Acumulados calculados a partir de variações mensais com 2 casas podem diferir
  em centésimos de ponto percentual dos acumulados divulgados pelos produtores
  (diferença máxima medida para o IPCA 12 meses: 0,0052 p.p.).
- O pacote do Zenodo não contém os dados; a reprodução histórica depende do
  repositório Git continuar acessível.
