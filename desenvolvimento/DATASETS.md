# Datasets no Kaggle e no Hugging Face

Como o conteúdo público do Observatório vira um dataset nas duas
plataformas e como a atualização mensal funciona. Estado atual:
**secrets cadastrados e primeira publicação feita em 28/12/2026**
nas duas plataformas. A primeira versão no Kaggle nasceu privada e
sem os históricos das séries; a causa e a correção estão na seção 1.

## 1. O pacote

`scripts/export_datasets.py` monta, a partir de `docs/data/` (gerado por `scripts/build_site.py`, o mesmo
conteúdo que o site serve), um pacote único que serve às duas
plataformas:

| Arquivo do pacote | Origem |
| --- | --- |
| `series.json` | Catálogo das séries (código SGS, nome, grupo, valor atual, data de referência) |
| `historicos-<codigo>_history.json` e `.csv` | Histórico de cada série do catálogo, na raiz do pacote |
| `taxas-juros.json` e `.csv` | Juros de crédito por instituição (serviço Olinda taxaJuros v2, Banco Central) |
| `combustiveis.json` e `.csv` | Preços de combustíveis (Levantamento de Preços de Combustíveis, ANP) |
| `LICENSE-DADOS.md` | Cópia dos termos de uso dos dados do repositório |
| `README.md` | Gerado pelo script: cartão do dataset com o front matter YAML do Hugging Face e o texto completo (conteúdo, fontes, licenças, citação) |
| `dataset-metadata.json` | Gerado pelo script, no formato do Kaggle, com licença ODbL-1.0, `"isPrivate": false` (dataset público), subtítulo, descrição e `resources` com a descrição de cada arquivo e os descritores de colunas dos tabulares |

O script confere antes de copiar: se faltar o histórico de alguma série
do catálogo, ele aborta sem gerar pacote, para o dataset nunca anunciar
um conteúdo que não tem. A contagem de séries do README sai do próprio
catálogo, não de um número fixo no texto.

Dois cuidados que a primeira publicação ensinou (28/12/2026):

- **Os históricos ficam na raiz do pacote**, com nomes
  `historicos-<codigo>_history.json` e `.csv`. A CLI do Kaggle ignora
  subdiretórios no envio por padrão (`--dir-mode skip`): com os
  históricos numa subpasta `historicos/`, só os 7 arquivos da raiz
  subiram e o log terminou verde, sem erro. O Hugging Face aceita
  subpastas, mas o pacote é um só, então o layout plano vale para as
  duas plataformas.
- **O dataset do Kaggle é público por decisão e por código.** O
  padrão do Kaggle é privado: sem o `"isPrivate": false` no metadata
  (e o `--public` na criação) a página fica invisível para quem não
  é o dono e responde 404 para visitantes. A publicação regarante os
  dois pontos a cada execução, em `preparar_metadata_kaggle` e no
  comando de criação de `scripts/publicar_datasets.py`.
- **Subtítulo e descrição sobem com a versão; descrição de arquivo
  e descritores de coluna, não.** A criação e cada nova versão da
  CLI mandam `subtitle` (validado entre 20 e 80 caracteres) e
  `description`, mas o campo `resources` (descrição por arquivo e
  `schema.fields` com nome, descrição e tipo de cada coluna) elas só
  usam para validar os caminhos e escolher os arquivos do envio.
  Quem aplica os dois é a atualização de metadados separada da CLI
  (`kaggle datasets metadata <id> -p <pasta> --update`), que
  converte os `resources` nas configurações do dataset. A primeira
  republicação com os metadados ricos (28/12/2026) provou a
  diferença em produção: o subtítulo entrou e as ações pendentes
  "Add file information" e "Include column descriptors"
  continuaram abertas, com a nota de usabilidade em 8,24. Por isso o
  `publicar_datasets.py` roda a atualização de metadados logo depois
  de cada subida bem-sucedida, e uma falha nela derruba a rodada: é
  o que faz o enriquecimento persistir sozinho a cada republicação
  mensal.
- **Palavras-chave: a atualização é mais exigente que a subida.** O
  Kaggle valida as palavras-chave contra o catálogo de tags dele.
  Na criação e na nova versão, as que estão fora do catálogo só
  geram um aviso (`invalidTags` na resposta) e nunca viram tag; na
  atualização de metadados, as mesmas palavras voltam como erro na
  resposta e a CLI sai com código 1 (mecanismo conferido no código
  da CLI 2.2.6, em `dataset_metadata_update`). A primeira rodada
  com a etapa de metadados (52377907576, de 28/12/2026) provou em
  produção: a versão subiu, o Hugging Face publicou e a rodada
  morreu na atualização, com o Kaggle listando sete palavras
  inválidas das nove do exportador: `inflation`, `interest rates`,
  `open data`, `banco central`, `central bank`, `fuel prices` e
  `time series`. As aceitas são só `economics` e `brazil`. Por isso
  a publicação filtra as rejeitadas **só para o arquivo da
  atualização** (`filtrar_palavras_chave_para_atualizacao`, com a
  lista e a evidência em `PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO`, em
  `publicar_datasets.py`): a subida continua lendo a lista completa
  do exportador, porque ela a tolera e porque uma palavra que o
  Kaggle passe a aceitar entra pela subida sem ninguém precisar
  mexer no exportador. Como as sete nunca viraram tag (a subida
  sempre as descartou com aviso), o filtro não tira nada que
  estivesse no ar, e as removidas são impressas no log de cada
  rodada, para a remoção não ser silenciosa.
- **A proveniência vai no metadata; a frequência e a capa ficam na
  interface.** A atualização de metadados monta as configurações
  inteiras a partir do arquivo e manda `userSpecifiedSources` mesmo
  quando o campo falta (como texto vazio), então a publicação
  regrava a proveniência em `preparar_metadata_kaggle`, com o mesmo
  texto salvo no campo Sources da página, para a etapa não apagar o
  que foi digitado na interface. Já `expectedUpdateFrequency` e a
  imagem de capa a CLI só envia quando estão no arquivo: o pipeline
  os deixa de fora de propósito, e os dois (frequência mensal e
  capa) seguem cuidados na interface web do Kaggle.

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
2. Gera o site com `scripts/build_site.py` e roda `scripts/export_datasets.py`
   sobre o `docs/data/` resultante.
3. Roda `scripts/publicar_datasets.py`, que publica onde houver secret:
   no Kaggle, cria o dataset `<usuario>/observatorio-de-taxas` na
   primeira vez e publica uma nova versão nas seguintes, sempre
   seguida da atualização de metadados da CLI, que é quem aplica a
   descrição dos arquivos e os descritores de colunas (ver a seção
   1); no Hugging Face, cria `<usuario>/observatorio-de-taxas` se
   não existir e envia a pasta do pacote (o nome do usuário sai do
   próprio token).

Sem os secrets de uma plataforma, a publicação dela é pulada com um
`AVISO` no log e o job termina verde. Com os secrets, uma falha de
verdade (token inválido, por exemplo) derruba o job, para aparecer na
aba Actions em vez de passar em silêncio.

**Os dois formatos de credencial do Kaggle.** A CLI do Kaggle aceita
dois formatos de credencial, cada um na sua variável de ambiente: a
chave legada (a do arquivo `kaggle.json` descrito na seção 3) vai em
`KAGGLE_KEY`; o token novo, de prefixo `KGAT_`, vai em
`KAGGLE_API_TOKEN`. Misturar dá erro: a CLI recusa o token `KGAT_` se
ele aparecer em `KAGGLE_KEY` (foi o que derrubou a rodada do workflow
de 28/12/2026, depois que o secret foi trocado por um token novo). O
secret `KAGGLE_KEY` do repositório guarda hoje um token `KGAT_`; o
workflow o expõe nas duas variáveis e o `publicar_datasets.py`
escolhe pelo prefixo: `KGAT_` sai só como `KAGGLE_API_TOKEN` no
ambiente da CLI, e uma chave legada sai só como `KAGGLE_KEY`.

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
   - Nome `KAGGLE_KEY`, valor: o campo `key` do `kaggle.json` (ou um
     token novo, de prefixo `KGAT_`; os dois formatos funcionam, ver
     a seção 2).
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
