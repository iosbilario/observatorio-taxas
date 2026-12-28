# v1.28.0: API pública, datasets e alcance em outros domínios

Desde a v1.27.0, publicada na madrugada de 28/12/2026, o Observatório passou a expor o que já coletava em formatos e lugares novos: os arquivos públicos de dados ganharam uma especificação OpenAPI com página interativa de testes, as páginas de juros ganharam a marcação estruturada de conjunto de dados que faltava e o pacote completo de dados passou a sair todo mês como dataset no Kaggle e no Hugging Face, público e com os históricos das 49 séries. O README documentou os fluxos das três coletas, e o período teve uma notícia editorial, a do ataque dos Estados Unidos a Cuba e os canais de efeito dela sobre dólar e combustíveis. O sitemap chegou a 1.066 endereços.

## API pública documentada (PRs #259 e #263)

Os arquivos JSON e CSV que o site já servia em /data/ ganharam uma especificação OpenAPI 3.0.3 em /openapi.json, com 16 caminhos documentados a partir de amostras reais de produção e todos conferidos no ar: o catálogo das 49 séries, os históricos em JSON e CSV, os retratos de juros e de combustíveis, o Focus, a PTAX, o Tesouro, o IPCA por região e grupo e os arquivos de apoio. Os esquemas registram as diferenças dos arquivos de verdade, como o ponto e vírgula e a vírgula decimal dos CSV contra o ponto decimal dos JSON. Ficaram de fora os caminhos internos ou sem formato público estável, com o motivo registrado no PR.

A página /api/ apresenta a especificação com o Swagger UI, com os arquivos da biblioteca dentro do próprio repositório, porque a política de segurança do site não libera biblioteca servida por CDN. O testar de verdade funciona, porque os caminhos documentados são GET públicos. A página entrou no rodapé de todas as páginas, na lista do llms.txt e ligada da página de dados abertos, e o sitemap passou a listar 1.066 endereços.

## Marcação de conjunto de dados nas páginas de juros (PR #260)

A seção /taxas-de-juros/ era a única sem a marcação schema.org de Dataset que as páginas por série e os índices de indicadores e de combustíveis já tinham. O índice e as 29 páginas de modalidade ganharam o JSON-LD gerado do mesmo retrato que alimenta as tabelas, com as 29 modalidades, as 818 linhas, a data de modificação, a licença ODbL do conjunto e os arquivos de distribuição em JSON, CSV e na especificação OpenAPI. As páginas de estado de combustíveis ficaram sem marcação própria, porque a recomendação para fatias de um mesmo conjunto é a marcação da seção.

## Datasets no Kaggle e no Hugging Face (PRs #261, #262, #264 e #265)

Um exportador novo monta o pacote de dataset a partir de docs/data/: o catálogo das 49 séries, os históricos em JSON e CSV das 49, os retratos de juros e de combustíveis, a licença dos dados e um README que também serve de cartão do dataset no Hugging Face, com a fonte e a atribuição de cada conjunto. O workflow datasets-mensal.yml roda no dia 5 de cada mês e republica nas duas plataformas quando os segredos de cada uma existem; sem o segredo, a plataforma é pulada com aviso e a rodada fecha verde. A agenda é a nativa do GitHub Actions, sem o acionamento externo que as coletas de maior frequência usam, porque um retrato mensal tolera atraso e uma rodada perdida se recupera por disparo manual.

A estreia no Kaggle precisou de duas correções, as duas com teste. O título do dataset passou de 53 para 44 caracteres para caber no limite da plataforma (PR #262). O pacote foi achatado e marcado como público, porque a ferramenta de publicação do Kaggle ignora subpastas por padrão e a visibilidade padrão é privada, o que tinha deixado os históricos de fora da primeira versão (PR #264). O dataset está público, com 105 arquivos e 3,66 MB, conferido sem login. No Hugging Face, o dataset saiu completo já na primeira rodada. Os metadados do Kaggle foram enriquecidos no PR #265, com subtítulo, descrição e descritores de colunas dos arquivos tabulares, e a página do dataset ganhou imagem de capa, proveniência e frequência mensal declaradas.

## README com os fluxos das três coletas (PR #256)

O README em português, o README em inglês, o guia do desenvolvedor e o llms.txt passaram a documentar as três frentes de coleta com diagramas: a horária do SGS, a semanal de juros no serviço Olinda às quartas e a de combustíveis da ANP aos sábados e às terças. A frequência da coleta da ANP foi corrigida nos quatro lugares onde aparecia errada, e a tabela de automações ganhou a linha do workflow de backlinks.

## Notícia do período (PRs #257 e #258)

A notícia do ataque dos Estados Unidos a Cuba tratou o fato pelos canais de efeito sobre os indicadores que o site acompanha, o petróleo e o câmbio, com atribuição dos dois lados, o bloco da semana de referência de combustíveis da ANP e a declaração destacada de que nenhuma série coletada mostrava efeito ainda, com a PTAX oficial mais recente, a de 24/12. A matéria saiu sem foto do evento, porque nenhuma imagem livre e de origem verificada foi encontrada, e ganhou uma ilustração gerada por inteligência artificial, com o crédito ao Observatório e a identificação do modelo declarados na própria página.

## Verificação

Cada PR do período entrou com CI verde e merge do mantenedor, e as peças foram conferidas em produção depois dos merges: a especificação respondendo em /openapi.json, a página /api/ no ar com os 16 caminhos, o dataset público e completo no Kaggle e o dataset no Hugging Face. A suíte completa fecha esta release com 706 testes.
