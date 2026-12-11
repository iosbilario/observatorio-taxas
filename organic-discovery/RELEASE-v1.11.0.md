# v1.11.0 — Segurança por hashes em todas as páginas, Acessos e cabeçalho que cabe

Esta versão endurece o site sem mudar as contas. A CSP passa a liberar os
scripts inline por hash em todas as páginas, em vez de `unsafe-inline`; o
Observatório de Acessos mostra de onde vêm as visitas e se o caminho do CDI
leva ao simulador; e o cabeçalho compacto deixa de esconder links ou colocar
o menu sobre os controles em qualquer largura.

## CSP por hashes em todas as páginas

- `scripts/csp_hashes.py` agora cobre todas as páginas de `docs/`. Nenhuma usa
  `'unsafe-inline'` em `script-src`: cada bloco inline é liberado pelo seu
  sha256. Páginas com AdSense ativo (`'strict-dynamic'`) ficam de fora para
  não quebrar o fallback exigido pelo Google.
- `tests/test_csp.py` confere todas as páginas: sem `unsafe-inline` e
  `unsafe-eval`, sem handler `on*=` ou `href="javascript:"`, e hashes iguais
  aos dos scripts inline.
- Dependências do coletor atualizadas com vulnerabilidades conhecidas:
  certifi 2026.11.20 e urllib3 2.8.0.

## Observatório de Acessos (/admin/)

- O painel interno de acessos passou a usar o menu, o rodapé, as fontes e os
  temas do site. Gráficos em SVG próprio, sem biblioteca externa, com linha
  vermelha pontilhada de média nos três gráficos.
- Novos recortes: visitantes dos últimos 30 dias contra os 30 anteriores,
  visitas por seção do site, páginas mais vistas, origem separada entre
  externo, direto e navegação interna, países, tamanho de tela, navegador e
  sistema. "De onde vêm" usa o total de visitantes da janela como
  denominador e junta grafias da mesma origem (Bing, ChatGPT).
- "Última hora registrada" mostra a última hora cheia antes da coleta, com o
  aviso de que não é "online agora". O dia corrente fica fora das horas
  completas.
- O coletor respeita o limite de taxa do GoatCounter (429), tenta de novo e
  não troca um bloco que falhou por zero: guarda a coleta anterior e avisa no
  painel quais blocos foram reaproveitados.

## Caminho do CDI ao simulador, e do IGP-M ao reajuste

- Convites logo abaixo da taxa nas fichas do CDI e do IGP-M, medidos com
  eventos no GoatCounter: clique no convite e cálculo feito pela pessoa.
- No simulador, "viu o resultado inicial" é separado de "mexeu e calculou", e
  o cálculo automático ao abrir a página não conta como uso.
- O painel mostra os dois caminhos, visitas, cliques e cálculos na mesma
  janela (desde 27/11/2026). Cada etapa é contada separadamente: não é taxa
  de conversão.
- Links do servidor MCP e do README levam `utm_source`/`utm_campaign` para
  separar os canais que o projeto controla.

## Cabeçalho e layout responsivo

- Abaixo de 1240 px, os links do menu descem para uma segunda linha em vez de
  passar por baixo do botão do GitHub e do tema. Com JavaScript, ficam atrás
  do botão Menu: `aria-expanded`, teclado, Escape devolve o foco, clique fora
  e volta à largura larga fecham. Sem JavaScript, os seis links continuam
  visíveis.
- Na home, o padding lateral voltou: `.principal` zerava o padding do `.wrap`.
  O catálogo escolhe o layout pela largura da própria lista (container query),
  e as grades de duas colunas encolhem com `minmax(0,1fr)`.
- Validado em Chrome de 320 a 1920 px, nas bordas dos breakpoints, zoom de
  125% e 200%, temas claro e escuro, sem rolagem horizontal.

## Outras mudanças

- Dependabot cobre também `servidor_mcp/requirements.txt`, com alertas e
  atualizações de segurança ligados. Uvicorn atualizado para 0.56.0.
- Dois testes que dependiam de valores de uma coleta específica passam a usar
  a mudança e a divulgação mais recentes, então não quebram a cada coleta.
- A main continua protegida contra exclusão e force-push. Os checks `testes`
  e `mcp` seguem obrigatórios para revisão dos PRs; o monitor continua
  publicando direto na main para manter a coleta autônoma.

## Reprodução

- **Histórica:** `git checkout v1.11.0` e rodar os geradores sem coletar
  (passo a passo em `desenvolvimento/REPRODUCAO.md`). `csp_hashes.py` recalcula
  os hashes da CSP de todas as páginas e faz parte da sequência.
- **Ferramentas:** os testes usam `node` para os scripts do navegador e
  simulam a API do GoatCounter, sem rede e sem token.

## Testes

321 testes do site (3 pulados: sem rede, sem `node` ou sem `cffconvert`) e
49 do servidor MCP. Novos nesta versão: CSP por hashes em todas as páginas, header
compacto e Escape no `node`, API do GoatCounter simulada para os blocos de acesso,
origens e funis, e os dois testes que deixaram de depender dos valores de uma
coleta específica.

## Limitações conhecidas

- O painel de acessos e o `stats.json` continuam públicos, com `noindex`.
  Se um dia houver receita ou dado restrito, esse painel precisa sair do
  GitHub Pages.
- Safari/WebKit não foi testado: o `safaridriver` exige habilitar a
  automação remota no Safari.
