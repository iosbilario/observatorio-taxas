# v1.18.0: admin privada, reações nas notícias e o ponto que caiu fora da série

Desde a v1.17.0, de 16/12/2026, entraram 15 pull requests. O Observatório ganhou uma admin de verdade, só do responsável pelo projeto, reações nas notícias e uma página de erro com a cara do site.

## Admin privada

A página de acessos saiu do site público. Agora ela mora em admin.observatoriodetaxas.tec.br, num Worker do Cloudflare com login do GitHub, e só a conta do responsável entra. Os dados de tráfego, campanhas por rede e citações ficam num armazenamento privado, gravados pelos coletores direto lá, sem arquivo público no site nem no repositório. O endereço antigo, /admin/, só redireciona para a nova, e os arquivos que antes qualquer pessoa podia baixar respondem 404. O domínio passou a usar o DNS do Cloudflare no plano gratuito, com os registros do site e do e-mail conferidos um a um antes da troca, sem queda.

## Notícias

A nona notícia entrou no ar, sobre o Relatório de Política Monetária de dezembro, que projeta o IPCA de 2027 acima do teto da meta, com gráfico da própria coleta e a conta do aluguel aberta. A notícia de LCI e LCA foi atualizada no mesmo endereço depois da sanção da Lei 15.588, sem vetos, com a situação datada corrigida. Na home, a notícia mais recente virou destaque em vidro sobre a foto, com crédito visível, e as seguintes seguem em cartões discretos.

## Reações

Cada notícia ganhou reações com emoji no fim do texto, contadas como nas redes sociais, sem login e sem dado pessoal. A escolha fica só no navegador de quem lê, trocar de reação move a contagem e tocar de novo remove. A contagem mora num Worker próprio, separado da admin, e só aceita chamadas do domínio do site.

## O ponto que caiu fora da série

A página de erro virou um gráfico com um ponto faltando e o 404 em destaque, dizendo abertamente que nenhum número foi inventado ali. Ela aponta para o painel, IPCA, CDI, dólar PTAX, todos os indicadores e divulgações, no tema claro e no escuro, no celular em pé e deitado.

## Correções

O login da admin ganhou diagnóstico que mostra o erro sem expor segredo, a autenticação passou a acontecer antes de qualquer arquivo da página ser servido, e a coleta de citações parou de quebrar depois que os arquivos públicos saíram. Referências velhas aos arquivos removidos saíram do código e dos textos, e a prévia automática do Cloudflare foi desligada para o check parar de falhar em todo PR sem esconder falha de verdade.

## Verificação

Cada mudança entrou por PR com CI verde e o pipeline completo regenerando o site sem diff inesperado. Depois da migração, uma auditoria conferiu site, Workers, DNS, coleta e arquivos removidos em produção, e o que ela achou foi corrigido na mesma leva. O sitemap chegou a 916 URLs.
