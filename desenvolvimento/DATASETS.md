# Datasets no Kaggle e no Hugging Face

Como o conteúdo público do Observatório vira um dataset nas duas
plataformas, como a atualização mensal funciona e o que falta configurar
à mão. Estado atual: **pacote e workflow prontos, publicação desligada
por falta dos secrets** (sem eles, o workflow roda, pula a publicação
com aviso no log e termina verde).

## 1. O pacote

`scripts/export_datasets.py` monta, a partir de `docs/data/` (o mesmo
conteúdo que o site serve), um pacote único que serve às duas
plataformas:

| Arquivo do pacote | Origem |
| --- | --- |
| `series.json` | Catálogo das séries (código SGS, nome, grupo, valor atual, data de referência) |
| `historicos/<codigo>_history.json` e `.csv` | Histórico de cada série do catálogo |
| `taxas-juros.json` e `.csv` | Juros de crédito por instituição (serviço Olinda taxaJuros v2, Banco Central) |
| `combustiveis.json` e `.csv` | Preços de combustíveis (Levantamento de Preços de Combustíveis, ANP) |
| `LICENSE-DADOS.md` | Cópia dos termos de uso dos dados do repositório |
| `README.md` | Gerado pelo script: cartão do dataset com o front matter YAML do Hugging Face e o texto completo (conteúdo, fontes, licenças, citação) |
| `dataset-metadata.json` | Gerado pelo script, no formato do Kaggle, com licença ODbL-1.0 |

O script confere antes de copiar: se faltar o histórico de alguma série
do catálogo, ele aborta sem gerar pacote, para o dataset nunca anunciar
um conteúdo que não tem. A contagem de séries do README sai do próprio
catálogo, não de um número fixo no texto.

Rodar à mão, para conferir o pacote:

```bash
python scripts/export_datasets.py --saida build/dataset
```

A saída padrão é `build/dataset/` (fora do versionamento, pela regra
`build/` do `.gitignore`).

## 2. A atualização mensal

O workflow `.github/workflows/datasets-mensal.yml` roda no dia 5 de cada
mês (14h17 UTC, 11h17 em Brasília) e sob demanda pela aba Actions:

1. Instala a CLI do Kaggle e o `huggingface_hub`, em versões exatas
   (dependências só da publicação; não entram no `requirements.txt` do
   site, que é o lock do coletor e das páginas).
2. Roda `scripts/export_datasets.py` sobre o `docs/data/` do commit.
3. Roda `scripts/publicar_datasets.py`, que publica onde houver secret:
   no Kaggle, cria o dataset `<usuario>/observatorio-de-taxas` na
   primeira vez e publica uma nova versão nas seguintes; no Hugging
   Face, cria `<usuario>/observatorio-de-taxas` se não existir e envia
   a pasta do pacote (o nome do usuário sai do próprio token).

Sem os secrets de uma plataforma, a publicação dela é pulada com um
`AVISO` no log e o job termina verde. Com os secrets, uma falha de
verdade (token inválido, por exemplo) derruba o job, para aparecer na
aba Actions em vez de passar em silêncio.

## 3. O que falta fazer à mão (Leandro)

Dois passos, nesta ordem. Os tokens vão direto das telas das
plataformas para a tela de secrets do GitHub, sem passar por chat nem
por arquivo do repositório.

### 3.1 Criar as contas e gerar os tokens

**Kaggle**

1. Criar a conta em https://www.kaggle.com (Register).
2. Abrir https://www.kaggle.com/settings, descer até a seção **API** e
   clicar em **Create New Token**. O site baixa um arquivo `kaggle.json`
   com dois campos: `username` e `key`. São eles que viram os secrets
   `KAGGLE_USERNAME` e `KAGGLE_KEY`.

**Hugging Face**

1. Criar a conta em https://huggingface.co/join.
2. Abrir https://huggingface.co/settings/tokens, clicar em **Create
   new token**, escolher o tipo **Write** (o nome do token é livre, por
   exemplo `observatorio-datasets`) e criar. Copiar o valor mostrado:
   é ele que vira o secret `HF_TOKEN`.

### 3.2 Cadastrar os três secrets no repositório

1. Abrir a tela de secrets do repositório:
   https://github.com/iosbilario/observatorio-taxas/settings/secrets/actions
   (caminho pela interface: **Settings → Secrets and variables →
   Actions**).
2. Clicar em **New repository secret** e criar, um por vez:
   - Nome `KAGGLE_USERNAME`, valor: o campo `username` do `kaggle.json`.
   - Nome `KAGGLE_KEY`, valor: o campo `key` do `kaggle.json`.
   - Nome `HF_TOKEN`, valor: o token de escrita do Hugging Face.

### 3.3 Primeira publicação

Com os secrets no lugar, rodar o workflow uma vez à mão: **Actions →
datasets-mensal → Run workflow**. Essa execução cria os datasets nas
duas plataformas; daí em diante, o agendamento mensal publica as
versões novas sozinho. Para conferir, abrir os logs do job (os passos
de publicação mostram a URL de cada dataset) e as páginas
`kaggle.com/datasets/<usuario>/observatorio-de-taxas` e
`huggingface.co/datasets/<usuario>/observatorio-de-taxas`.

## 4. Licenças, em resumo

O detalhamento oficial é o `LICENSE-DADOS.md`; o README do pacote o
repete para quem baixa fora do GitHub. Em resumo: as séries do Banco
Central (SGS) e as taxas de juros do serviço Olinda são ODbL 1.0, com
atribuição ao Banco Central; os preços de combustíveis são de livre
utilização com atribuição à ANP; e as séries de outros produtores
redistribuídas pelo SGS (IBGE, FGV IBRE, B3, MTE) não são relicenciadas
pelo Observatório, seguem os termos de cada produtor, com citação.

Por isso o cartão do Hugging Face declara `license: other` e aponta
para o `LICENSE-DADOS.md`, em vez de prometer uma licença única que não
cobre todos os conjuntos. No Kaggle, que só aceita um nome da lista
deles, o metadata declara ODbL-1.0 (a licença do conjunto principal) e
o README do pacote carrega a explicação completa.
