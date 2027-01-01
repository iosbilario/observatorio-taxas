# v1.33.0: o site gerado na publicação e os trechos de código copiáveis

Desde a v1.32.0, publicada em 31/12/2026, o Observatório mudou a forma de publicar: o repositório passou a guardar só a fonte, e o site é gerado do zero por um workflow a cada publicação. A pasta `docs/`, com 1.555 arquivos e 187 MB regravados a cada coleta, saiu do Git. Na mesma janela, os trechos de código do site ganharam um bloco único com botão de copiar e saiu uma notícia sobre o desconto federal da gasolina em janeiro. Foram 3 PRs mergeados, além do PR desta release. Para quem visita, os endereços das páginas, a API e o servidor MCP continuam os mesmos.

## O site gerado na publicação (PR #325)

Até a v1.32.0, cada coleta regravava as páginas e as commitava junto com os dados. Um PR que mudasse o menu ou um script comum trazia mais de mil arquivos gerados, e dois PRs abertos ao mesmo tempo entravam em conflito em páginas que ninguém tinha editado.

Agora a fonte mora em `site/` (páginas mantidas à mão, CSS, JS, fontes, fotos e áudios), `scripts/`, `partials/` e `data/`. O `scripts/build_site.py` gera o site inteiro em `docs/`, que virou pasta de build e está no `.gitignore`. A geração leva cerca de 30 segundos, não acessa a rede e não altera arquivo versionado.

O workflow `deploy.yml` gera e publica o site a cada push na `main` e no fim das coletas. Se a geração falhar ou sair incompleta, nada é publicado e o site no ar continua como estava. As coletas passaram a commitar só `data/` (a de hora em hora, também o `CHANGELOG.md`), e o aviso aos buscadores roda depois da publicação. O `validate.yml` gera o site com o mesmo comando do deploy, confere que nada versionado mudou e roda os testes sobre o resultado.

Focus e Tesouro Direto passaram a ser coletados num passo próprio do monitor; antes, a geração das páginas acessava a rede. Os testes que dependiam dos dados do dia foram corrigidos para não quebrar quando a coleta muda.

Os recibos do VAR e os demonstrativos novos apontam para `data/` no commit dos dados, no lugar de `docs/data/`. Os antigos continuam valendo: nos 1.312 commits que mexeram nos dados, os históricos das duas pastas são idênticos.

## Trechos de código copiáveis (PR #324)

O padrão CodeBlock do Refy entrou nos exemplos de código do site: o endereço do servidor em `/mcp/` e em `/en/mcp/`, o trecho de incorporação da Retransmissora e o da home, que não tinha botão de copiar. O bloco tem rótulo, botão de copiar que funciona pelo teclado e a confirmação pelo aviso único que estreou na v1.32.0. A cópia mantém as quebras de linha e os recuos do trecho. Nenhuma página ganhou script novo.

## Notícia do período (PR #327)

O desconto federal de PIS/Pasep e Cofins na gasolina cai de R$ 0,89 para R$ 0,79 por litro em janeiro de 2027, pelo Decreto nº 13.226, de 30/12/2026. A matéria faz a conta do repasse integral na bomba, cerca de R$ 0,07 por litro, e avisa que o preço do posto é livre. Traz o gráfico da coleta semanal da ANP e narração. Foi a primeira notícia publicada no formato novo, com foto e áudio em `site/noticias/`.

## O que muda para quem contribui

- **Edite a fonte.** Página mantida à mão, CSS, JS e imagem ficam em `site/`. Nada de `docs/` entra em commit.
- **Foto e áudio de notícia** vão em `site/noticias/<slug>/`. O texto continua em `scripts/build_noticias.py`.
- **Para ver o site localmente:** `python scripts/build_site.py` e depois `python -m http.server 8000 --bind 127.0.0.1 --directory docs`.
- **O clone precisa do histórico completo**, porque o `/historico/` e a versão dos dados saem dele. Num clone raso, rode `git fetch --unshallow`.
- **Em `site/`, deixe vazio o que o build preenche:** o conteúdo entre marcadores, o `?v=` dos arquivos e os hashes da CSP.
- **PR aberto antes desta versão** vai conflitar em `docs/`. Descarte esse lado e leve para `site/` o que tiver sido editado à mão.

O README, o [CONTRIBUTING.md](../CONTRIBUTING.md) e o [Guia do desenvolvedor](../desenvolvimento/GUIA.md) foram atualizados para a estrutura nova. O guia ganhou uma seção de como voltar atrás.

## O que muda para quem usa os dados

- Os endereços em `https://observatoriodetaxas.tec.br/data/` continuam os mesmos.
- Saíram do ar `/data/1619.json` e `/data/29543.json`, cópias antigas que nenhuma página usava. Os históricos dessas séries (`1619_history.json` e `29543_history.json`) continuam.
- Quem lia arquivos direto do GitHub em `main/docs/data/` deve trocar para o endereço do site. Links presos a um commit ou a uma tag antiga continuam funcionando.

## Verificação

As notas cobrem os PRs mergeados desde a v1.32.0, #324, #325 e #327, que entraram com CI verde e merge do mantenedor. O site gerado foi comparado com o `docs/` que estava versionado: 1.554 arquivos em comum, com diferenças só nos caminhos, versões e datas que a mudança previa e na imagem do resumo do mês, que varia com a versão da biblioteca que a desenha. O primeiro deploy e a primeira coleta no formato novo terminaram com sucesso em 31/12/2026, e o mantenedor conferiu o site no ar.
