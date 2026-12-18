# v1.20.0: de 27 para 48 séries

Desde a v1.19.0, de 17/12/2026, entraram 4 pull requests. O site quase dobrou a cobertura, de 27 para 48 séries, ganhou a notícia do PAF 2027 e a verificação de saúde ficou menos nervosa.

## 21 séries novas

A cobertura nova veio do estudo do catálogo do mcp-brasil-macro (MIT, de Thaís Schavarski), com cada código conferido na fonte antes de entrar e o crédito de curadoria nos READMEs. Tudo entrou pelo caminho que já existia, sem mudar a arquitetura: coleta no SGS, ficha técnica, página em português e núcleo em inglês, dados abertos e servidor MCP.

- Crédito da família: endividamento das famílias (29037) e comprometimento de renda (29034), que respondem o quanto a renda já está comprometida.
- Inflação detalhada: preços administrados (4449), itens livres (11428), serviços (10844), índice de difusão (21379) e o núcleo de médias aparadas (4466). Administrados é a série que explica conta de luz, gasolina e plano de saúde dentro do IPCA.
- Juros e crédito por modalidade: spread médio (20783), juros do crédito livre para pessoa física (20740), juros do financiamento imobiliário com taxas de mercado (20772), saldos do financiamento imobiliário (20612), do consignado (20579), do cartão rotativo (20587) e do cheque especial (20573), e a inadimplência do cartão parcelado (21128).
- Fiscal pelo SGS: dívida bruta do governo geral (13762), resultado primário (5793) e resultado nominal (5727) em % do PIB, sem depender de planilha. A ficha do primário registra a convenção da NFSP, em que positivo é déficit.
- Trabalho e referência: estoque de empregos formais do Novo CAGED (28763, produtor MTE), IBC-Br com ajuste sazonal (24364) e a meta de inflação (13521).

A contagem nova foi varrida para o site todo, os READMEs, a página de dados e a wiki, e a coleta horária já roda com 48 de 48 séries respondendo. O sitemap foi a 959 URLs e o repositório cresceu cerca de 2,6 MB com as 42 páginas novas.

## Notícia do PAF 2027

O monitor editorial publicou a notícia do Plano Anual de Financiamento de 2027, com a dívida pública federal projetada entre R$ 10,9 e R$ 11,5 trilhões e a meta de reduzir o peso da Selic na dívida, com embed da série da Selic do próprio site. A notícia da PTAX de dezembro também foi atualizada na mesma URL com o fechamento de 17/12, separando as duas réguas: dólar comercial a R$ 5,6771, queda de 1,72% no dia, e PTAX a R$ 5,7256, queda de 0,75%, porque a PTAX é média da manhã e a queda forte foi à tarde.

## Verificação de saúde sem soluço

A verificação de saúde acusou duas vezes um 301 intermitente da borda da Cloudflare na API da admin deslogada, que nas checagens seguintes respondia o 401 certo. Cada checagem agora repete até 3 vezes e só vira problema se falhar em todas, e falha persistente continua acusando.

## Verificação

Cada mudança entrou por PR com CI verde nos dois jobs. Depois do merge das séries, as páginas novas foram conferidas em produção respondendo 200, a home mostra 48 séries em 6 temas e a coleta seguinte ao merge terminou com as 48 séries OK e nenhuma falha. A conferência visual das fichas novas no celular segue como a verificação que falta.
