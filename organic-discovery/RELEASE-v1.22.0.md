# v1.22.0: notícias com versão falada

Desde a v1.21.0, também de 19/12/2026, entraram 6 pull requests. A novidade que amarra todos eles é que as notícias do Observatório ganharam versão falada: toda notícia agora traz, no topo do texto, o player "Ouvir esta notícia", com a narração completa do artigo, controle de velocidade e um contador de reproduções que só o autor enxerga, na admin privada.

## Ouvir esta notícia, nas dez notícias

O player estreou na notícia do PAF 2027 e, no mesmo dia, foi estendido às outras nove notícias do site. A narração usa uma voz sintetizada única e fixa, e o roteiro de cada artigo é adaptado para a fala antes de gerar o áudio: números, valores e siglas vão por extenso, porque quem ouve não tem a tabela na frente, e legenda de foto, legenda de gráfico e lista de fontes ficam fora do áudio, com o aviso de que as fontes estão na página. Nenhum fato nem número muda entre o texto e a fala. No site, o arquivo vai leve (mono a 48 kbps, servido da pasta da própria notícia) e nada baixa antes do play.

O cartão do player segue o padrão dos vizinhos de compartilhar e reações: foto do autor à esquerda do título, a duração da narração ao lado do player ("11 min 37 s", no caso do PAF) e, junto do título, o símbolo universal de acessibilidade em azul, com o texto acessível "Recurso de acessibilidade, narração por voz sintetizada" para leitor de tela. É esse texto que separa as duas coisas: a foto é do autor, a voz é sintetizada. O mecanismo mora na fonte que gera as notícias, então notícia nova nasce com o player quando tem áudio e sai sem buraco quando ainda não tem, e o fluxo de gerar a narração entrou na documentação de reprodução do repositório.

## Velocidade sob controle, no padrão dos players de notícia

O controle de velocidade passou por três formas até assentar. A primeira, um menu suspenso nativo, tinha um defeito real: no Safari do iPhone, a velocidade escolhida com o áudio parado era descartada quando a reprodução começava, porque o motor de mídia nasce em 1×. A correção guarda a taxa escolhida e reaplica no play e no começo da reprodução, e uma bancada de testes executável simula esse comportamento do Safari para o defeito não voltar. A segunda forma, uma fileira de pílulas de vidro, funcionava, mas a estética destoava do cartão e uma regra genérica de botão herdada das calculadoras empilhava as pílulas em largura total no celular.

A forma final segue o padrão dos players de notícia que o leitor já conhece: uma pílula única e pequena no canto da linha do player, mostrando a velocidade atual. Tocando nela, abre um menu compacto com sete velocidades, de 0,5× a 2×, com a atual destacada em dourado suave. Escolhida a nova velocidade, o menu fecha e a pílula passa a mostrar a taxa nova.

## Contador de reproduções, na admin privada

Cada primeiro play de um carregamento de página soma uma reprodução para aquela notícia, gravada no mesmo cofre de dados das reações do site, sem serviço novo e sem custo. O play nunca espera o contador: se o serviço estiver fora, a reprodução segue e a página nem percebe. Os números aparecem só para o autor, na admin privada, no cartão de notícias mais engajadas, com o total de reproduções por notícia ao lado das reações. Na página pública, nenhum contador aparece.

## Acessibilidade com porta de entrada

A página de acessibilidade ganhou duas ações visíveis na seção "Achou uma barreira? Conta para a gente": um botão que abre a criação de issue no GitHub já com título e corpo sugeridos, e um botão de e-mail com o assunto pronto, em vez de só o endereço escrito no texto. A mesma página ganhou a seção "Notícias também para ouvir", que destaca a versão falada das notícias e aponta para a página de notícias, para a promessa e o recurso ficarem no mesmo lugar.

## Verificação

Cada mudança entrou por PR com CI verde nos dois jobs, e a suíte principal fechou em 534 testes. Depois dos merges, o player foi conferido em produção na página do PAF: foto, ícone, duração e pílula no lugar, menu abrindo com as sete velocidades e a reprodução em 1,5× avançando mais rápido que o relógio. A rota do contador respondeu ao vivo contando um play de teste, e a página de acessibilidade serviu os dois botões e a seção nova. A primeira carga de uma página recém-mergeada ainda pode mostrar a versão anterior por causa do cache de 4 horas do site; recarregando, vem a nova.
