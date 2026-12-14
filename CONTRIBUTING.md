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
python -m unittest discover -s tests -v
```

Os testes rodam sem rede, sobre os dados já commitados em `data/` e `docs/`.

## A regra do HTML gerado

Quase tudo em `docs/` é gerado pelos scripts de `scripts/`. Não edite HTML gerado na mão, porque a próxima coleta sobrescreve e o CI reprova. Mude a fonte, que pode ser um script gerador, um parcial em `partials/` ou um dado em `data/`, rode o pipeline e commite o resultado junto.

O pipeline de regeneração, na ordem que o CI usa:

```bash
python scripts/build_pages.py
python scripts/build_correcao.py
python scripts/build_indicadores.py
python scripts/build_ferramentas.py
python scripts/build_guias.py
python scripts/build_mudancas.py
python scripts/build_divulgacoes.py
python scripts/build_calendario.py
python scripts/build_historico.py
python scripts/build_evolucao.py
python scripts/render_index.py
python scripts/sync_nav.py
python scripts/adsense.py
python scripts/csp_hashes.py
```

Se você mexeu só em documentação fora de `docs/`, como este arquivo, não precisa regenerar nada.

## O que um PR precisa ter

O workflow `validate.yml` roda em todo PR e confere três coisas: os testes passam sobre o `docs/` commitado, os geradores reproduzem o `docs/` commitado sem diferença (a página inicial fica de fora, porque o carimbo dela leva o hash do commit) e os testes passam de novo sobre o resultado regenerado. Um segundo job roda os testes do servidor MCP em `servidor_mcp/`.

Na prática, um PR pronto tem:

- testes verdes localmente, com teste novo quando a mudança é de comportamento
- páginas regeneradas pelo pipeline, se alguma fonte mudou
- descrição curta do que mudou e por quê, com link para a issue quando houver
- número novo sempre com fonte e data, porque o projeto inteiro vive de número rastreável

## Licenças

O código é MIT, como diz o arquivo [LICENSE](LICENSE). As séries do Banco Central são ODbL 1.0, como diz o [LICENSE-DADOS.md](LICENSE-DADOS.md). Dados de IBGE, FGV e B3 aparecem no site com a procedência de cada produtor e não são relicenciados pelo projeto, então não copie esses dados para fora daqui assumindo ODbL, e não proponha mudança que misture as licenças.

Ao contribuir, você concorda que o seu código entra sob MIT.
