# Fontes das regras fiscais das calculadoras

Cada arquivo desta pasta guarda regras com vigência, fonte oficial e data de
conferência. Parâmetro sem fonte oficial não entra no arquivo. Mudança de lei
cria uma versão nova na lista, e nunca edita a versão antiga. A página de cada
calculadora exibe a data da última conferência da regra que usou.

Conferência de 28/12/2026, feita nas fontes abaixo.

| Arquivo | Regra | Fonte oficial | Conferido em |
|---|---|---|---|
| renda-fixa.json | Tabela regressiva de IR sobre o rendimento (22,5%, 20%, 17,5%, 15%) | Lei nº 11.033/2004, art. 1º, texto compilado no Planalto | 28/12/2026 |
| renda-fixa.json | IOF sobre o rendimento em resgate com menos de 30 dias | Decreto nº 6.306/2007, art. 32 e Anexo, texto compilado no Planalto | 28/12/2026 |
| renda-fixa.json | IRRF de 5% em LCI, LCA, CRI, CRA e LIG emitidos e integralizados a partir de 01/01/2027; isenção preservada para os emitidos e integralizados até 31/12/2026 | Lei nº 15.588/2026, arts. 36, 38 e 40, IV, no Planalto (leitura direta dos artigos nesta conferência) | 28/12/2026 |
| renda-fixa.json | Custódia da B3 no Tesouro Direto, 0,20% ao ano, em vigor desde 01/01/2022 (antes, 0,25%) | Página de custos e tributos do Tesouro Direto (tarifa da B3, não é imposto; reconferir na implantação e de tempos em tempos) | 28/12/2026 |
| bolsa.json | Bolsa: 15% comum, 20% day trade, isenção de R$ 20 mil em vendas de ações no mês, dedo-duro, DARF 6015 e compensação de prejuízos por caixa | Lei nº 11.033/2004, arts. 2º e 3º, I, no Planalto, e páginas oficiais da Receita sobre cálculo, pagamento e compensações em bolsa | 28/12/2026 |
| bolsa.json | FII: 20% sobre o ganho na venda de cotas | Lei nº 8.668/1993, arts. 17 e 18, no Planalto | 28/12/2026 |
| darf-atraso.json | Multa de mora de 0,33% ao dia, teto de 20%, e juros pela Selic mensal mais 1% no mês do pagamento | Lei nº 9.430/1996, art. 61, no Planalto | 28/12/2026 |
| credito.json | IOF do crédito à pessoa física: diária de 0,0082%, teto de 365 dias, adicional de 0,38% | Decreto nº 6.306/2007, art. 7º, I, b, item 2, § 1º e § 15, texto compilado no Planalto | 28/12/2026 |
| credito.json | CET pela fórmula oficial | Resolução CMN nº 4.881/2020, art. 4º, no Banco Central | 28/12/2026 |

Pontos que seguem sem confirmação em fonte oficial aberta e, por regra do
plano, ficam fora de qualquer cálculo até frente específica: dividendos de
BDR; caixa separada de prejuízos de FII e Fiagro; corte de 365 dias do fundo
de curto prazo no come-cotas; regulamentação da cobrança dos 5% da Lei
15.588/2026 (renovação, repactuação e reabertura de emissão).
