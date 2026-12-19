# v1.21.0: skill embutida no MCP e indicadores em tabela única

Desde a v1.20.0, de 18/12/2026, entraram 3 pull requests. O servidor MCP passou a carregar o próprio manual de instruções, a página de indicadores virou uma tabela única derivada do catálogo e a notícia do salário mínimo de 2027 ganhou a aprovação do Orçamento.

## O MCP agora ensina a usar as séries

O servidor MCP do Observatório passou a servir uma skill embutida, a consultar-observatorio, pela extensão Skills do MCP. Quem conecta o servidor num assistente compatível recebe junto um texto curto que ensina a usar as 48 séries do jeito certo: qual série é a Selic meta e qual é a efetiva, por que contrato se lê pela PTAX e não pelo dólar comercial, por que no resultado primário da NFSP o número positivo quer dizer déficit e a regra de citar produtor, código da série, data de referência e o link da página em toda resposta.

O mapa de séries da skill é gerado do próprio catálogo do servidor a cada subida, e um teste anti-deriva quebra a suíte se a skill citar uma série fora do catálogo, para o manual não envelhecer quando uma série nova entra. O servidor subiu para a versão 0.1.1 (server.json 1.14.2), o initialize das revisões antigas do protocolo segue respondendo e quem usa outros assistentes, como o ChatGPT, continua conectando igual, porque esses clientes não leem a extensão e as 4 ferramentas não mudaram. A validação em produção conferiu a descoberta com a extensão declarada e os métodos de skill respondendo. No diretório do Claude, a exibição da skill depende do scan da Anthropic, que pode levar até um dia depois da mudança.

## Indicadores em tabela única, direto do catálogo

A página /indicadores/ foi redesenhada: saiu a lista de tabelas separadas por grupo, com as colunas nascendo em posições diferentes em cada uma, e entrou uma tabela única com as larguras de coluna definidas uma vez, os 6 temas como linhas de cabeçalho dentro da tabela e pílulas com a contagem de cada tema no topo. A versão em inglês ganhou os mesmos grupos, na mesma ordem do catálogo.

Por baixo, a listagem deriva da fonte única das séries e a divergência virou erro, não descuido silencioso: a construção valida catálogo, coleta e fichas e para nomeando o código que faltar, e um teste novo confere se o índice publicado, a home, a página de dados, o sitemap e o llms.txt batem com o total do catálogo. A mesma varredura corrigiu contagens escondidas que a busca por texto não achava, como a lateral da home em português e o "and 23 more" do inglês, e completou o Ministério do Trabalho e Emprego como produtor do CAGED nos rodapés que só citavam o Banco Central. A frase da fonte do índice também ficou fiel ao que o site coleta hoje: a maioria das séries vem da API pública do SGS do Banco Central e o estoque de empregos formais vem do Novo CAGED.

## Salário mínimo de 2027 com Orçamento aprovado

A notícia do salário mínimo foi atualizada na mesma URL com a situação de 18/12: o Ministério do Planejamento confirmou o valor de R$ 1.743 em 11/12, pela regra do INPC de 4,89% com ganho real de 2,5% no teto, e na noite de 17/12 o Congresso aprovou o Orçamento de 2027 com o mínimo nesse valor. O que falta é o decreto presidencial, esperado para antes do Natal, e o artigo diz isso com a ressalva de que as contas do relatório da Comissão Mista de Orçamento usaram R$ 1.741. Se o decreto trouxer outro número, é o número do decreto que vale e a notícia será atualizada de novo.

## Verificação

Cada mudança entrou por PR com CI verde nos dois jobs, e a suíte principal fechou em 527 testes. Depois dos merges, a página de indicadores foi conferida em produção com as 48 linhas e os 6 grupos na tabela única, o servidor MCP respondeu à descoberta com a extensão e a notícia do salário mínimo serviu a caixa de situação nova. A conferência visual do redesenho foi feita em desktop, notebook e celular em pé e deitado, nos temas claro e escuro.
