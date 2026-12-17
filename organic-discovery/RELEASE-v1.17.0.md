# v1.17.0: Notícias com a conta aberta, home em vidro e coleta com reserva

Desde a v1.16.0, de 13/12/2026, entraram 29 pull requests. O Observatório ganhou uma seção de Notícias, uma home nova na linguagem do Refy Design e uma coleta mais difícil de derrubar.

## Notícias

Seção nova em /noticias/, com hub, feed próprio e oito textos publicados: LCI e LCA, Focus e IPCA, salário mínimo de 2027, IGP-10, nova cesta do IPCA, PTAX de dezembro, escala 5x2 e IPC-S. Cada notícia traz o que mudou, desde quando vale, quem é afetado e a conta na prática, com gráfico incorporado da própria coleta do site. Quando o índice da manchete não é série que o Observatório coleta, como IGP-10 e IPC-S, o texto diz isso abertamente e mostra a série relacionada que ele acompanha. Notícias com foto mostram miniatura no hub e na home, e toda notícia tem botões discretos de compartilhar para WhatsApp, Instagram, Facebook e X, com copiar link.

## Home e navegação em vidro

A home virou uma grade bento na linguagem em vidro do Refy Design, respeitando todas as seções que já existiam, e o menu virou uma pílula de vidro flutuante no site inteiro, igual na home e nas páginas internas. Os botões seguiram o Tema Vidro, em pílula, com respiro entre eles.

## Coleta e dados mais confiáveis

O monitor ganhou registro de conferência, então o aviso de dado velho mede o tempo desde a última conferência, e não desde a última mudança de valor. A coleta ganhou a interface OData do Banco Central como reserva quando a principal falha, sem migrar de interface. A comparação de valores passou a ser numérica, acabando com revisões falsas por mudança de formato, e as campanhas da admin passaram a somar o detalhe inteiro antes de ordenar.

## Performance

O carimbo de conferência saiu do HTML de todas as páginas e passou a ser lido de um arquivo só, então uma conferência sem dado novo não toca mais em centenas de arquivos. As fontes foram subsetadas de forma reproduzível e a página típica ficou mais leve.

## Autoria e distribuição

A página Sobre nomeia o autor, notícias e guias ganharam assinatura, e o sitemap ficou mais enxuto, com Notícias e Guias em destaque na home. O repositório ganhou código de conduta e guia de contribuição em português e inglês, entrou em listas brasileiras de APIs públicas e o Instagram do site passou a apontar para a conta nova, @observatorio.de.taxas, em 925 links.

## Verificação

Cada mudança entrou por PR com CI verde e o pipeline completo regenerando o site sem diff inesperado. O sitemap chegou a 915 URLs.
