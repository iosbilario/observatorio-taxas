# Como contribuir

[English](CONTRIBUTING.en.md)

Obrigado pelo interesse. O Observatório de Taxas é um site estático gerado por scripts Python, com os dados versionados neste repositório. A visão geral está no [README](README.md) e os detalhes operacionais no [guia do desenvolvedor](desenvolvimento/GUIA.md). Aqui fica o caminho curto para o seu primeiro PR.

## Antes de começar

Correção pequena, como texto, link quebrado ou número errado, pode ir direto para issue ou PR. Mudança grande, como série nova, página nova ou troca de comportamento de uma ferramenta, vale discutir antes na [discussão #109](https://github.com/iosbilario/observatorio-taxas/discussions/109) ou numa issue, para ninguém gastar horas numa direção que o projeto não vai seguir.

Ao participar, você concorda com o [código de conduta](CODE_OF_CONDUCT.md).

## Rodando local

Você precisa de Python 3.12 ou mais novo. As dependências são um lock com hashes, então instale do jeito que o CI instala:

```bash
git clone https://github.com/iosbilario/observatorio-taxas.git
cd observatorio-taxas
pip install --require-hashes -r requirements.txt
python scripts/build_site.py              # gera o site em docs/ (uns 30 s, sem rede)
python -m unittest discover -s tests -v
python -m http.server 8000 --bind 127.0.0.1 --directory docs   # para ver o site em http://127.0.0.1:8000
```

Os testes rodam sem rede, sobre os dados de `data/` e o site gerado em `docs/`.

## A regra do HTML gerado

`docs/` é a pasta de build: não está no Git, e o `build_site.py` apaga e refaz tudo a cada rodada. Mude a fonte:

- `site/`: páginas mantidas à mão (capa, embed, VAR, Rebobinar, Retransmissora, apoie, sobre...), CSS, JS, fontes, imagens e áudios
- `site/noticias/<slug>/`: foto e áudio de cada notícia (o texto fica em `scripts/build_noticias.py`)
- `scripts/`: geradores das demais páginas
- `partials/`: menu e rodapé, que o build replica em todas as páginas
- `data/`: séries e retratos, gravados pelos coletores

Nas páginas de `site/`, o que fica entre marcadores (`nav:start`, `rodape:start`, `boletim:inicio`...), o `?v=` dos assets e os hashes da CSP são preenchidos no build. Deixe vazio.

O commit leva só a fonte. O `/historico/` e o hash dos dados saem do histórico do Git, então o clone precisa ser completo (`git fetch --unshallow`, se for raso).

## O que um PR precisa ter

O workflow `validate.yml` roda em todo PR: gera o site com o mesmo comando do deploy, confere que o build não mexeu em arquivo versionado e roda os testes sobre o resultado. Um segundo job roda os testes do servidor MCP em `servidor_mcp/`, e um terceiro abre as páginas principais num navegador headless e reprova erro de console, link quebrado e rolagem lateral no celular e no embed ([como rodar localmente](desenvolvimento/GUIA.md#conferência-do-site-gerado)).

Na prática, um PR pronto tem:

- testes verdes localmente, com teste novo quando a mudança é de comportamento
- só fonte no commit, nada de `docs/`
- descrição curta do que mudou e por quê, com link para a issue quando houver
- número novo sempre com fonte e data, porque o projeto inteiro vive de número rastreável

## Licenças

O código é MIT, como diz o arquivo [LICENSE](LICENSE). As séries do Banco Central são ODbL 1.0, como diz o [LICENSE-DADOS.md](LICENSE-DADOS.md). Dados de IBGE, FGV e B3 aparecem no site com a procedência de cada produtor e não são relicenciados pelo projeto, então não copie esses dados para fora daqui assumindo ODbL, e não proponha mudança que misture as licenças.

Ao contribuir, você concorda que o seu código entra sob MIT.
