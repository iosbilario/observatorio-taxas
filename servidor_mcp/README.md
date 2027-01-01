# Servidor MCP do Observatório de Taxas

Um servidor MCP remoto (Streamable HTTP), público, sem login e somente de
leitura, para ChatGPT, Claude e outros clientes MCP. A mesma implementação
atende as duas plataformas.

Página pública: [observatoriodetaxas.tec.br/mcp](https://observatoriodetaxas.tec.br/mcp/).

## Arquitetura

```
SGS/BCB ──(robô de hora em hora, monitor.yml)──> data/*.json ──> GitHub Pages
                                                              │ /data/<codigo>_history.json
                                                              ▼
                      ChatGPT / Claude ──HTTPS──> servidor MCP (este diretório)
                                                  cache de 10 min, sem banco
```

- O servidor **não** consulta o SGS. Lê os JSON que o site já publica, então
  devolve exatamente os números do Observatório, com a data da coleta.
- Os cálculos importam as funções do site: `fator_periodo` de
  `scripts/build_correcao.py` (calculadora de correção) e `acumulado` de
  `scripts/build_pages.py` (páginas de reajuste). Não há fórmula paralela.
- Sem estado: `stateless_http=True`, respostas JSON, sem sessão nem banco.
- Deploy independente do GitHub Pages: o site continua estático e não depende
  do servidor.

| Arquivo | Papel |
| --- | --- |
| `servidor.py` | MCP (SDK oficial `mcp` 2.3.0), rotas `/mcp` e `/health`, limite de taxa, limites de tamanho |
| `skill.py` | A skill `consultar-observatorio`, gerada de `catalogo.py` e servida pela extensão Skills (SEP-2640) |
| `ferramentas.py` | As 4 ferramentas como funções puras, validação e erros estruturados |
| `catalogo.py` | Produtor, distribuidor, unidade, periodicidade, natureza e licença de cada série |
| `dados.py` | Leitura dos JSON publicados com timeout, limite de bytes e cache |
| `conferir_endpoint.py` | Cliente MCP oficial que confere um endpoint real |
| `Dockerfile`, `../render.yaml` | Deploy |
| `plugin-openai/` | Pacote para o diretório de plugins do ChatGPT |
| `tests/` | Testes |

## Ferramentas

Todas com `title` e `readOnlyHint: true`, `destructiveHint: false`,
`idempotentHint: true`, `openWorldHint: false`.

| Ferramenta | Entrada | Saída principal |
| --- | --- | --- |
| `get_latest_indicator` | `indicador` | valor, unidade, data de referência, competência, data da coleta, produtor, código SGS, fonte, URL no site |
| `get_indicator_history` | `indicador`, `data_inicial`, `data_final` | pontos, unidade, cobertura pedida/retornada/disponível, versão dos dados; até 500 pontos com `paginacao.proxima_data_inicial` |
| `calculate_adjustment` | `valor`, `indice`, `data_inicial`, `data_final` | taxa acumulada, fator, valor final, valores arredondados como no site, fórmula, memória mês a mês, link equivalente no site |
| `compare_indicators` | `indicadores` (2), `data_inicial`, `data_final` | resumo de cada série, metodologia, cobertura; alinhamento ponto a ponto só para mesma natureza, unidade e periodicidade |

Datas: `AAAA-MM-DD` ou `AAAA-MM`. Indicadores: código SGS ou apelido (`selic`,
`selic-efetiva`, `selic-mensal`, `tr`, `poupanca`, `dolar`, `dolar-compra`,
`euro`, `ibc-br`).

**Regra do cálculo:** igual à calculadora de correção do site, aplica as
variações dos meses **posteriores** ao mês inicial até o mês final. Um
reajuste de 12 meses até julho de 2026 é `data_inicial=2025-07`,
`data_final=2026-07`. Só índices de variação mensal são aceitos.

## Skill via MCP (extensão Skills, SEP-2640)

O servidor também entrega uma skill, `consultar-observatorio`, o manual de
uso das 4 ferramentas: fluxo padrão, mapa de séries, convenções de leitura
(PTAX x dólar comercial, meta x Selic efetiva, sinal da NFSP), séries
suspensas, regra do cálculo e citação obrigatória da fonte.

- Declaração: `io.modelcontextprotocol/skills` e a capability `resources`
  na resposta de `server/discover`, na revisão **2026-07-28** do protocolo.
  O `initialize` das revisões antigas continua respondido, então clientes
  sem a extensão (o conector do ChatGPT, por exemplo) usam as ferramentas
  como antes.
- Métodos: `skills/list` e `skills/get` (manifesto com digest SHA-256 e
  tamanho) e `resources/read` para os bytes do `SKILL.md`.
- O texto é **gerado de `catalogo.py`** a cada subida do servidor (mapa de
  séries e lista de suspensas), e `tests/test_skill.py` falha se a skill
  citar código ou apelido fora do catálogo.
- Quem carrega: Claude Code (2.1.331+, ou 2.1.347+ para conector vindo do
  claude.ai) e os chats do Claude com o conector. No diretório do Claude, a
  Anthropic escaneia cada versão nova da skill antes de liberar, e a
  exibição pode levar até um dia depois da mudança de revisão.
- A skill é só texto de orientação: `allowed-tools`, `hooks` e afins são
  ignorados nessa via. Ela não aprova ferramenta nem restringe nada.

**Erros:** `isError: true` com JSON `{erro, mensagem, ...}`. Códigos:
`indicador_desconhecido`, `indicador_suspenso`, `data_invalida`,
`periodo_invertido`, `periodo_fora_do_alcance`, `periodo_sem_dados`,
`valor_invalido`, `indice_nao_aplicavel`, `parametro_invalido`,
`fonte_indisponivel`, `resposta_grande`. HTTP 429 `limite_de_taxa` com
`Retry-After`.

**Datas:** `data_referencia` é a data do ponto no SGS; `data_ultima_coleta` é
a última coleta com mudança feita pelo Observatório; `data_divulgacao` é
sempre `null` porque o projeto não registra a divulgação oficial.

## Licenciamento das séries

| Séries | Produtor | Situação no MCP |
| --- | --- | --- |
| 432, 1178, 4390, 226, 25, 1, 10813, 21619, 24363 | Banco Central | **Expostas** (ODbL 1.0, conferida no Portal de Dados Abertos do BCB; atribuição em cada resposta) |
| 433, 13522, 188, 24369 | IBGE | **Suspensas**: sem autorização clara de redistribuição automatizada verificada |
| 189, 190 | FGV IBRE | **Suspensas**: os termos do portal da FGV IBRE proíbem reprodução sem autorização |

As suspensas respondem `indicador_suspenso` com o motivo e onde consultar. A
liberação é uma decisão do proprietário: depois de confirmar os termos com o
produtor, definir `OBS_MCP_LIBERAR_RESTRITAS=1` no serviço. A licença MIT
cobre só o código. Detalhes em [`../LICENSE-DADOS.md`](../LICENSE-DADOS.md).

A ODbL exige atribuição e que bases derivadas publicadas fiquem sob a mesma
licença; isso vale para quem redistribuir as respostas.

## Segurança e limites

- Somente leitura: nenhuma ferramenta grava, envia ou paga nada.
- Validação por esquema (Pydantic) e nas funções; corpo de requisição até 64 KB.
- Até 500 pontos por série e 256 KB por resposta.
- Limite de taxa: 120 requisições/min por cliente e 1.200/min no total; `/health` fica de fora. Ajustável por `OBS_MCP_LIMITE_POR_MINUTO`.
- Cliente identificado por hash do IP com sal aleatório, só em memória, por até 60 s. O IP não é gravado. A fonte é o `CF-Connecting-IP`, que a borda da Cloudflare na frente do Render sobrescreve com o IP real (pedido que já traz esse cabeçalho é rejeitado na borda), com o `True-Client-IP` de reserva, também sobrescrito. O `X-Forwarded-For` nunca vale pelo primeiro valor, que o cliente escreve como quiser: sem o cabeçalho da borda, ele é contado pela direita, pulando os saltos confiáveis do proxy (`OBS_MCP_SALTOS_CONFIAVEIS`, padrão 1).
- Logs: nome da ferramenta, resultado, bytes e tempo. Sem parâmetros, sem IP, sem log de acesso do uvicorn (`--no-access-log`).
- Proteção contra DNS rebinding quando `OBS_MCP_HOSTS` é definido.
- Imagem com usuário sem privilégios, dependências com hash (`requirements.txt`).
- Sem credenciais: nada a configurar como segredo.

## Hospedagem (custo R$ 0)

| Opção | Custo | Limites gratuitos | Riscos |
| --- | --- | --- | --- |
| **Render, Web Service Free** (escolhida) | R$ 0, sem cartão | 512 MB, 0,1 CPU, 750 h/mês por workspace, 5 GB de banda/mês (plano Hobby desde abr/2026) | Dorme após 15 min sem tráfego (~1 min para acordar); sem cartão, excedente suspende o serviço em vez de cobrar |
| Hugging Face Spaces (Docker, CPU básica) | R$ 0 | 2 vCPU, 16 GB | Dorme após inatividade; política de uso voltada a demos de ML |
| Fly.io / Railway / Cloud Run | Exigem cartão | Créditos ou cotas com cobrança automática acima do limite | Fora do requisito de custo zero |
| Cloudflare Workers | R$ 0 | 100 mil req/dia | Exigiria reescrever em JS/TS ou Python Workers e duplicar as fórmulas |

Render atende sem duplicar código e sem cartão. Para o arranque a frio, as
duas plataformas toleram respostas lentas na primeira chamada; se a revisão
reclamar, a alternativa gratuita é um ping externo a cada 10 min (consome
horas: 750 h cobrem um serviço 24/7 em mês de 31 dias) — decisão do
proprietário, não incluída.

**Não cadastrar cartão no Render.** Com cartão, banda acima de 5 GB passa a
ser cobrada (US$ 0,15/GB).

## Rodar localmente

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install --require-hashes -r servidor_mcp/requirements.txt
OBS_MCP_DADOS=data uvicorn servidor_mcp.servidor:app --host 127.0.0.1 --port 8000
python -m servidor_mcp.conferir_endpoint http://127.0.0.1:8000/mcp
python -m unittest discover -s servidor_mcp/tests -t . -v
```

Sem `OBS_MCP_DADOS`, o servidor lê os JSON públicos do site. Para testar no
MCP Inspector: `npx @modelcontextprotocol/inspector` e conectar em
`http://127.0.0.1:8000/mcp` (Streamable HTTP).

## Deploy no Render (feito em 12/11/2026)

No ar em `https://observatorio-taxas-mcp.onrender.com/mcp`, num workspace
próprio do Render, plano Free e **sem cartão cadastrado** (excedentes suspendem
o serviço em vez de cobrar). Cartão, horas Free e cota de tráfego são por
workspace: não criar este serviço num workspace que tenha cartão.

Para refazer do zero:

1. render.com → entrar com o GitHub → criar um workspace novo, sem cartão.
2. **New → Blueprint** → repositório `iosbilario/observatorio-taxas`, branch `main` (lê `render.yaml`, plano `free`). Deixar `OBS_MCP_HOSTS` e `OBS_MCP_OPENAI_CHALLENGE` vazios.
3. `python -m servidor_mcp.conferir_endpoint https://<host>/mcp`.
4. **Environment → Add variable**: `OBS_MCP_HOSTS` = host gerado, sem `https://`. Salvar e conferir de novo.
5. Se o host não for `observatorio-taxas-mcp.onrender.com`, atualizar `plugin-openai/mcp.json` e `site/mcp/index.html`.

Domínio próprio (`mcp.observatoriodetaxas.tec.br`) é opcional. Antes de
configurar, conferir se o plano do workspace cobra por domínio próprio.

## Verificação de domínio da OpenAI

A rota `GET /.well-known/openai-apps-challenge` devolve, em texto puro, o valor
de `OBS_MCP_OPENAI_CHALLENGE` (404 se a variável estiver vazia). Na submissão:

1. Copiar o token mostrado em **MCPs → Connect**.
2. Render → **Environment → Add variable**: `OBS_MCP_OPENAI_CHALLENGE` = token. Salvar e esperar o deploy.
3. Conferir: `curl -s https://observatorio-taxas-mcp.onrender.com/.well-known/openai-apps-challenge`.
4. Voltar ao portal e clicar em verificar. A OpenAI checa a raiz do host do MCP, por isso a rota fica no próprio servidor.

## Checklist — ChatGPT (diretório de plugins)

Referência: [Upload and submit your plugin](https://developers.openai.com/plugins/deploy/submission) e [plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines).

- [x] Servidor no ar em HTTPS e `conferir_endpoint.py` verde
- [x] Teste no ChatGPT como plugin pessoal ([Plugins](https://chatgpt.com/plugins) → **+** → **Add custom MCP server**, sem autenticação): Meta Selic e correção pela Selic conferidas com o site em 12/11/2026
- [ ] Verificação de identidade (individual ou empresa "LBP Tecnologia") em platform.openai.com → Organization settings; a submissão é rejeitada sem ela
- [x] Vídeo de demonstração gravado ([YouTube, não listado](https://www.youtube.com/watch?v=knDs-DyEkCU)) e `review.demo_recording_url` preenchido em `plugin.json`
- [ ] Gerar o ZIP: `cd servidor_mcp/plugin-openai && zip -r ../observatorio-de-taxas-plugin.zip plugin.json mcp.json assets`
- [ ] platform.openai.com/plugins → **Upload new or existing plugin** → escolher a identidade verificada → enviar o ZIP
- [ ] **MCPs → Connect**: autenticação "nenhuma"; verificar o domínio conforme a seção acima
- [ ] Aguardar o scan das 4 ferramentas e resolver os achados
- [ ] Conferir em **Review details** os 5 casos positivos e 3 negativos importados (não há credenciais: o serviço é público)
- [ ] **Submit for review**, aceitar as declarações; após aprovação, **Publish plugin**

## Checklist — Claude (diretório de conectores)

Referência: [Submit a connector](https://claude.com/docs/connectors/building/submission), [pre-submission checklist](https://claude.com/docs/connectors/building/review-criteria) e [Add a connector that isn't in the directory](https://claude.com/docs/connectors/custom/add-unlisted).

- [x] Servidor no ar em HTTPS, acessível pela internet pública
- [x] Cada ferramenta com `title` e `readOnlyHint` (testado em `test_protocolo.py`)
- [x] Teste como conector personalizado ([Customize → Connectors](https://claude.ai/customize/connectors) → **+** → **Add custom connector**; funciona também no plano Free): correção pela Selic de 2024-12 a 2025-12 conferida com o site em 12/11/2026
- [x] Materiais: documentação ([/mcp/](https://observatoriodetaxas.tec.br/mcp/)), política de privacidade ([/privacidade/](https://observatoriodetaxas.tec.br/privacidade/)), contato de suporte, ícone (`site/mcp/icone.png`)
- [ ] Credenciais de teste: não se aplica (sem login); declarar no portal que o serviço é público
- [ ] Portal de desenvolvedor do Claude → enviar o conector e confirmar o passo **Test & launch**. Conferir no portal se a submissão exige plano pago
- [ ] Domínio do servidor correspondendo ao serviço: se a revisão pedir, configurar `mcp.observatoriodetaxas.tec.br`

## Pendências antes de publicar nos diretórios

1. **Verificação de identidade** na OpenAI e token de domínio em `OBS_MCP_OPENAI_CHALLENGE`.
2. **Domínio próprio**, se a revisão de alguma das plataformas pedir.
3. **Séries do IBGE e da FGV**: seguem suspensas até confirmação dos termos.
