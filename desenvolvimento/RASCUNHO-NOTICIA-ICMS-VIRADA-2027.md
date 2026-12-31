# Rascunho de notícia: a virada do ICMS dos combustíveis (1º de fevereiro de 2027)

**Estado: RASCUNHO, fora do ar.** Este arquivo mora só nesta branch. Ele não está
em `scripts/build_noticias.py`, não entra no hub de notícias, não entra no sitemap
e não é publicado por nenhum pipeline. Ele existe para o Leandro revisar o texto
da virada com calma e decidir a publicação na época certa. Quando for publicado,
o corpo abaixo entra em `build_noticias.py` como função `corpo_*` nova, com a
entrada correspondente em `ARTIGOS`, nos moldes das matérias recentes.

Preparado em 31/12/2026, junto da tabela do ICMS na página de combustíveis e da
referência ao imposto novo na página do ICE-UF (mesmo PR).

## Decisão que fica para a virada

A matéria de anúncio, "ICMS de gasolina, diesel e GLP sobe em fevereiro de 2027"
(publicada em 29/12/2026), avisa no texto que "quando os valores novos entrarem
em vigor, esta mesma matéria será atualizada". Este rascunho é a matéria nova da
virada, de registro do fato e de leitura do repasse. Na virada, o Leandro decide:
publicar esta como matéria nova (o anúncio vira o histórico dela, com link nos
dois sentidos) ou aproveitar o texto dela na atualização da matéria de dezembro.
O rascunho serve aos dois caminhos, porque o corpo não depende da escolha.

## O que falta para fechar (checklist da virada)

1. **A primeira pesquisa da ANP com preços de fevereiro de 2027.** A seção "A
   primeira bomba com o imposto novo" está marcada como PENDENTE no corpo, no
   lugar dos números, e a fonte correspondente idem. Sem essa pesquisa, nenhum
   preço de bomba de fevereiro é afirmado.
2. **Atualizar a semana de referência da seção "O tamanho do reajuste".** O
   rascunho usa a semana de 20 a 26 de dezembro de 2026 (a última fechada em
   31/12/2026) e nomeia a semana no texto. No fechamento, trocar pela semana
   mais recente da ANP anterior à virada e refazer as percentagens e as fatias
   do imposto. O gráfico mensal também é regenerado do retrato mais novo de
   `data/combustiveis.json`.
3. **Conferir o Decreto nº 13.226, de 30 de dezembro de 2026** (o
   restabelecimento parcial de PIS e Cofins sobre a gasolina em janeiro),
   citado de passagem no corpo, e ajustar a menção ao texto final do decreto.
4. **Narração.** Não entra agora, porque a matéria não está fechada. Depois do
   fechamento, gerar o áudio do Alex no fluxo normal das notícias e preencher
   `audio` e `audio_segundos` nos metadados.
5. **Capa.** O rascunho reaproveita a foto da bomba (Harry Wood, Wikimedia
   Commons, CC BY-SA 2.0), a mesma da matéria de anúncio, como foto ilustrativa
   provisória. No fechamento, conferir se a capa se repete no hub; se repetir,
   trocar por outra foto licenciada no padrão editorial da casa.

## Metadados sugeridos (para a entrada em ARTIGOS)

- slug: `icms-combustiveis-entra-em-vigor-fevereiro-2027`
- titulo: "ICMS dos combustíveis entra em vigor: gasolina, diesel e GLP com imposto novo em fevereiro"
- h1: "ICMS da gasolina, do diesel e do gás de cozinha sobe hoje, 1º de fevereiro de 2027, e o repasse à bomba não é automático"
- desc: "Os valores novos do ICMS dos combustíveis, dos Convênios ICMS 127 e 128 de 2026 do Confaz, entraram em vigor em 1º de fevereiro de 2027: gasolina e etanol anidro a 1,64 real por litro, diesel e biodiesel a 1,30 real por litro e GLP a 1,54 real por quilo. Veja o tamanho do imposto na bomba e por que o repasse ao preço final depende de cada posto e de cada revenda."
- resumo: "Sobre o preço médio da bomba de antes da virada, o reajuste equivale a 1,09 por cento na gasolina, a 1,93 por cento no diesel e a 0,78 por cento no botijão de 13 quilos, se o repasse for integral. No tanque de 50 litros, são 3,50 reais a mais na gasolina e 6,50 reais no diesel."
- publicado: 1º de fevereiro de 2027 (preencher no fechamento)
- imagem: foto-bomba.jpg (provisória, ver item 5 do checklist)
- imagem_credito: "Harry Wood, via Wikimedia Commons"
- imagem_alt: "Bomba de combustível em posto no Brasil, com os bicos de etanol comum, gasolina aditivada e gasolina comum lado a lado"
- imagem_largura: 1200, imagem_altura: 675
- audio: entra depois do fechamento (item 4 do checklist)

## Corpo da matéria (HTML, no formato das funções corpo_* de build_noticias.py)

```html
<div class="situacao">
<p><strong>Situação em 1º de fevereiro de 2027.</strong> Os valores novos do ICMS dos combustíveis
entraram em vigor hoje, pelos Convênios ICMS nº 127 e nº 128, de 27 de outubro de 2026, do Confaz,
publicados no Diário Oficial da União de 28 de outubro pelo Despacho nº 50, com ratificação
nacional no Ato Declaratório nº 27, de 29 de outubro. Até ontem, 31 de janeiro, valiam os valores
antigos. Esta matéria registra a virada do imposto e o tamanho dele na bomba; o que a bomba fez com
o imposto novo entra na primeira pesquisa semanal da ANP com preços de fevereiro, na seção marcada
mais abaixo, quando ela for publicada.</p>
</div>

<figure class="foto">
<img src="foto-bomba.jpg" width="1200" height="675" fetchpriority="high"
alt="Bomba de combustível em posto no Brasil, com os bicos de etanol comum, gasolina aditivada e gasolina comum lado a lado"/>
<figcaption>Bomba de combustível em posto no Brasil, com os bicos de etanol, gasolina aditivada e
gasolina comum lado a lado, em foto ilustrativa. Foto de
<a href="https://commons.wikimedia.org/wiki/File:Ethanol_fuel_pump_Brazil.jpg">Harry Wood, via Wikimedia Commons</a>,
sob a <a href="https://creativecommons.org/licenses/by-sa/2.0/">licença Creative Commons Atribuição-CompartilhaIgual 2.0</a>,
que permite uso com crédito. O recorte em 16 por 9 é nosso, a foto original é em 4 por 3.</figcaption>
</figure>

<p class="resposta">O imposto estadual sobre combustíveis é um valor fixo por litro ou por quilo,
igual no país inteiro, e ele ficou mais caro hoje, 1º de fevereiro de 2027. A gasolina ganhou
<strong>7 centavos por litro</strong> de ICMS, o diesel ganhou <strong>13 centavos por litro</strong>
e o gás de cozinha ganhou <strong>7 centavos por quilo</strong>, o que dá 91 centavos a mais no
botijão de 13 quilos. Imposto maior não quer dizer bomba mais cara no mesmo tamanho: o repasse ao
preço final depende de cada posto e de cada revenda, e é a pesquisa da ANP que vai medi-lo, semana
a semana, a partir de agora.</p>

<h2>Os valores que passam a valer</h2>
<ul>
<li><strong>Gasolina e etanol anidro.</strong> O ICMS passa de 1,57 para 1,64 real por litro, alta de 7
centavos, ou 4,5 por cento. É o Convênio ICMS nº 127, que altera o Convênio ICMS nº 15, de 2023. O
etanol anidro é o que entra na mistura da gasolina vendida nos postos.</li>
<li><strong>Diesel e biodiesel.</strong> O ICMS passa de 1,17 para 1,30 real por litro, alta de 13 centavos,
ou 11,1 por cento, a maior dos três. É o Convênio ICMS nº 128, que altera o Convênio ICMS nº 199, de
2022.</li>
<li><strong>Gás de cozinha, o GLP.</strong> O ICMS passa de 1,47 para 1,54 real por quilo, alta de 7 centavos,
ou 4,8 por cento, também pelo Convênio ICMS nº 128, que cobre ainda o gás liquefeito derivado de gás
natural. No botijão de 13 quilos, o imposto embutido vai de 19,11 para 20,02 reais.</li>
</ul>
<p>Esse imposto é monofásico, quer dizer que ele é cobrado uma única vez, no começo da cadeia, na
refinaria, no produtor ou no importador, e depois embutido no preço que circula até a bomba. Como o
valor é fixo por litro, ele não sobe nem desce com o preço do posto, e é por isso que existe uma
atualização anual marcada. A Lei Complementar nº 192, de 2022, manda o Confaz revisar os valores, e
a conta deste ano comparou os preços médios mensais que a ANP divulgou de fevereiro a setembro de
2026 com os do mesmo período de 2025, segundo a nota do Comsefaz, o comitê dos secretários estaduais
de Fazenda.</p>

<h2>O tamanho do reajuste na bomba de antes da virada</h2>
<p>O Observatório coleta toda semana o Levantamento de Preços de Combustíveis da ANP, a mesma
pesquisa que alimenta a conta do Confaz. Na semana de 20 a 26 de dezembro de 2026, a última fechada
quando este texto foi preparado, a média do Brasil ficou em 6,44 reais por litro de gasolina comum,
6,73 reais por litro de diesel e 116,00 reais no botijão de 13 quilos. O gráfico abaixo é dessa
coleta, com o histórico mensal da gasolina e do diesel desde 2021.</p>
<figure class="embed">
<svg viewBox="0 0 800 300" width="100%" role="img" aria-label="Histórico mensal do preço médio da gasolina comum e do diesel no Brasil, de janeiro de 2021 a novembro de 2026, na coleta da ANP republicada pelo Observatório de Taxas" style="display:block;width:100%;max-width:100%;height:auto;border:1px solid var(--linha);border-radius:10px;background:#fff">
<line x1="46" y1="276" x2="790" y2="276" stroke="#9aa39d" stroke-width="1"/>
<line x1="46" y1="26" x2="790" y2="26" stroke="#e3e3e3" stroke-width="1"/>
<text x="46" y="18" font-size="12" fill="#555">máx 7.46 reais</text>
<text x="46" y="292" font-size="12" fill="#555">mín 3.70 reais</text>
<path d="M46.0 214.5 L56.6 192.6 L67.3 157.2 L77.9 159.6 L88.5 149.3 L99.1 143.8 L109.8 135.8 L120.4 127.4 L131.0 117.8 L141.7 100.3 L152.3 73.6 L162.9 78.5 L173.5 80.8 L184.2 83.1 L194.8 55.8 L205.4 40.3 L216.1 38.0 L226.7 39.9 L237.3 119.7 L247.9 163.5 L258.6 189.4 L269.2 196.7 L279.8 186.7 L290.5 191.4 L301.1 186.1 L311.7 183.4 L322.3 154.9 L333.0 155.5 L343.6 163.5 L354.2 164.2 L364.9 148.9 L375.5 142.2 L386.1 134.3 L396.7 140.9 L407.4 147.5 L418.0 149.5 L428.6 151.5 L439.3 139.6 L449.9 140.2 L460.5 136.3 L471.1 132.3 L481.8 132.9 L492.4 120.3 L503.0 115.7 L513.7 117.7 L524.3 117.0 L534.9 116.3 L545.5 113.7 L556.2 111.0 L566.8 99.1 L577.4 100.4 L588.1 101.7 L598.7 104.4 L609.3 107.7 L619.9 109.0 L630.6 110.4 L641.2 110.4 L651.8 109.7 L662.5 111.7 L673.1 110.4 L683.7 101.7 L694.3 103.0 L705.0 83.8 L715.6 73.8 L726.2 80.5 L736.9 81.8 L747.5 85.1 L758.1 87.8 L768.7 87.1 L779.4 89.1 L790.0 91.8" fill="none" stroke="#B8912A" stroke-width="2"/>
<path d="M46.0 276.0 L56.6 259.1 L67.3 239.1 L77.9 242.4 L88.5 224.6 L99.1 222.3 L109.8 216.7 L120.4 215.2 L131.0 207.5 L141.7 187.2 L152.3 165.5 L162.9 166.3 L173.5 156.4 L184.2 150.1 L194.8 103.8 L205.4 83.0 L216.1 67.2 L226.7 43.3 L237.3 26.0 L247.9 49.9 L258.6 66.5 L269.2 85.8 L279.8 84.4 L290.5 99.1 L301.1 101.1 L311.7 119.0 L322.3 130.9 L333.0 138.9 L343.6 164.8 L354.2 188.1 L364.9 193.4 L375.5 155.5 L386.1 117.7 L396.7 117.7 L407.4 117.7 L418.0 128.3 L428.6 132.3 L439.3 129.6 L449.9 132.3 L460.5 130.9 L471.1 130.9 L481.8 131.6 L492.4 127.0 L503.0 126.3 L513.7 127.0 L524.3 126.3 L534.9 124.3 L545.5 121.0 L556.2 117.7 L566.8 97.7 L577.4 99.7 L588.1 108.4 L598.7 119.0 L609.3 125.0 L619.9 125.0 L630.6 123.0 L641.2 123.6 L651.8 124.3 L662.5 123.0 L673.1 122.3 L683.7 119.7 L694.3 120.3 L705.0 58.5 L715.6 38.0 L726.2 58.5 L736.9 71.2 L747.5 82.5 L758.1 89.8 L768.7 76.5 L779.4 57.2 L790.0 57.2" fill="none" stroke="#2E7D52" stroke-width="2"/>
<circle cx="790" cy="91.8" r="3.5" fill="#B8912A"/>
<circle cx="790" cy="57.2" r="3.5" fill="#2E7D52"/>
<g font-size="12" fill="#555"><text x="46" y="298">2021</text><text x="174" y="298">2022</text><text x="301" y="298">2023</text><text x="429" y="298">2024</text><text x="556" y="298">2025</text><text x="684" y="298">2026</text></g>
<g font-size="13"><text x="560" y="48" fill="#2E7D52">Diesel, 6.99 reais em novembro</text><text x="560" y="112" fill="#B8912A">Gasolina, 6.47 reais em novembro</text></g>
</svg>
<figcaption>Preço médio mensal de revenda da gasolina comum (linha dourada) e do diesel (linha
verde) no Brasil, em reais por litro, de janeiro de 2021 a novembro de 2026. Fonte: Levantamento de
Preços de Combustíveis da ANP, na coleta do Observatório de Taxas, retrato de 29 de dezembro de
2026. A média semanal mais recente e a média de cada estado ficam na página completa, em
<a href="../../combustiveis/">Combustíveis</a>.</figcaption>
</figure>
<p>Medido contra essa bomba de antes da virada, e supondo repasse integral do imposto ao preço
final, o reajuste representa o seguinte.</p>
<ul>
<li><strong>Gasolina.</strong> Os 7 centavos são 1,09 por cento dos 6,44 reais do litro. A fatia do ICMS no
preço médio sobe de 24,4 para 25,5 por cento. Num tanque de 50 litros, a conta aumenta 3,50
reais.</li>
<li><strong>Diesel.</strong> Os 13 centavos são 1,93 por cento dos 6,73 reais do litro, e a fatia do ICMS
sobe de 17,4 para 19,3 por cento. Num tanque de 50 litros, são 6,50 reais a mais. O diesel pesa
além do tanque de quem dirige, porque ele entra no frete e chega ao preço de quase tudo que viaja de
caminhão.</li>
<li><strong>Botijão de gás.</strong> Os 91 centavos do botijão de 13 quilos são 0,78 por cento dos 116,00
reais da média nacional.</li>
</ul>

<h2>Repasse não é automático</h2>
<p>Repasse integral é hipótese de conta, não promessa de preço. O imposto é cobrado no começo da
cadeia, sobre o combustível que sai da refinaria, do produtor ou do importador a partir de hoje;
o estoque que o posto comprou antes pagou o imposto antigo. O preço da bomba também responde ao
petróleo, ao câmbio e à concorrência entre postos, então o preço de fevereiro pode subir mais ou
menos que o imposto, e em ritmos diferentes por estado e por cidade. O que está decidido e
publicado é o valor do imposto, e é ele que esta matéria registra. Quem quer acompanhar a bomba
encontra a média da semana e a de cada estado em <a href="../../combustiveis/">Combustíveis</a>, e o
efeito por estado aparece na edição de fevereiro do
<a href="../../combustiveis/indice/">ICE-UF, o índice de combustíveis por estado</a>, que usa as
médias mensais da ANP.</p>
<p>Um cuidado de leitura: janeiro teve um movimento federal separado, o restabelecimento parcial
da cobrança de PIS e Cofins sobre a gasolina pelo Decreto nº 13.226, de 30 de dezembro de 2026.
Os dois movimentos, o federal de janeiro e o estadual de fevereiro, têm donos, datas e
instrumentos diferentes, e não devem ser somados como se fossem um só na hora de ler a bomba.</p>

<h2>A primeira bomba com o imposto novo</h2>
<p><strong>[PENDENTE, AGUARDA A ANP: esta seção entra no fechamento, quando a ANP publicar a
primeira pesquisa semanal com preços de fevereiro de 2027. Nela vão a semana de referência, as
médias do Brasil de gasolina, diesel e botijão nessa semana, a comparação com a última semana de
janeiro e a leitura do repasse, inclusive por estado. Enquanto a pesquisa não sai, nenhum preço
de bomba de fevereiro é afirmado nesta matéria.]</strong></p>

<p>Este texto é informativo e não é recomendação financeira. Preço de combustível muda por vários
motivos além do imposto, e a média nacional não é o preço do posto da sua rua.</p>

<h2>Para continuar a conta</h2>
<p><a class="pill" href="../../combustiveis/">Combustíveis, preços da ANP</a> <a class="pill" href="../../combustiveis/indice/">ICE-UF, o índice por estado</a> <a class="pill" href="../../noticias/icms-gasolina-diesel-glp-sobe-fevereiro-2027/">O anúncio do reajuste, em dezembro</a> <a class="pill" href="../../indicadores/ipca/">Indicador do IPCA</a></p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Confaz, Conselho Nacional de Política Fazendária. Convênio ICMS nº 127, de 27 de outubro de 2026, que fixa o ICMS da gasolina e do etanol anidro em 1,64 real por litro, e Convênio ICMS nº 128, de 27 de outubro de 2026, que fixa o ICMS do diesel e do biodiesel em 1,30 real por litro e o do GLP e do GLGN em 1,54 real por quilo, os dois com efeitos a partir de 1º de fevereiro de 2027. Publicados pelo Despacho Confaz nº 50, de 27 de outubro de 2026, no Diário Oficial da União de 28 de outubro de 2026, edição 204, seção 1, página 36, com ratificação nacional pelo Ato Declaratório nº 27, de 29 de outubro de 2026.</li>
<li>Comsefaz. <a href="https://comsefaz.org.br/novo/wp-content/uploads/2026/10/Nota-ad-rem-2027-2.pdf">Nota sobre a atualização das alíquotas ad rem de 2027</a>, de 28 de outubro de 2026, com a metodologia da atualização anual da Lei Complementar nº 192, de 2022, a comparação dos preços médios mensais da ANP de fevereiro a setembro de 2026 com o mesmo período de 2025 e os valores novos.</li>
<li>Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de Combustíveis, semana de 20 a 26 de dezembro de 2026 e histórico mensal até novembro de 2026, na coleta do Observatório de Taxas de 29 de dezembro de 2026, publicada em <a href="../../combustiveis/">Combustíveis</a>. Médias do Brasil de 6,44 reais por litro de gasolina comum, 6,73 reais por litro de diesel e 116,00 reais no botijão de 13 quilos.</li>
<li>Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de Combustíveis. <strong>[PENDENTE: a primeira semana de preços de fevereiro de 2027, a entrar no fechamento, com a semana de referência e as médias do Brasil e por estado.]</strong></li>
<li>Imagem: esta notícia não tem foto do fato. A virada é de um valor de imposto, sem evento fotográfico próprio. A matéria abre com foto ilustrativa de bomba de combustível em posto no Brasil, de Harry Wood, via Wikimedia Commons, sob a licença Creative Commons Atribuição-CompartilhaIgual 2.0, com o crédito junto a ela.</li>
</ul>

```
