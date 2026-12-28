#!/usr/bin/env python3
# ===========================================================================
# publicar_datasets.py — Publica o pacote montado por export_datasets.py
# no Kaggle e no Hugging Face.
#
# Credenciais, só por variável de ambiente (nunca em arquivo do repo):
#   KAGGLE_USERNAME                usuário do Kaggle
#   KAGGLE_KEY ou KAGGLE_API_TOKEN credencial do Kaggle, num de dois
#                                  formatos: a chave legada (a do
#                                  kaggle.json) vai em KAGGLE_KEY; o
#                                  token novo, de prefixo KGAT_, vai
#                                  em KAGGLE_API_TOKEN, porque a CLI
#                                  recusa KGAT_ em KAGGLE_KEY
#   HF_TOKEN                       token de escrita do Hugging Face
#
# Sem as variáveis de uma plataforma, a publicação dela é PULADA com um
# aviso claro no log e o script termina bem: o workflow mensal não deve
# falhar enquanto os secrets não forem cadastrados. Se as variáveis
# existem e a publicação falha de verdade (token inválido, rede, cota),
# o script termina com erro para a falha aparecer na aba Actions.
#
# Kaggle: usa a CLI oficial (pacote kaggle). Se o dataset ainda não
# existe na conta, cria; se existe, publica uma nova versão. O dataset
# é público: o metadata sai com "isPrivate": false (garantido aqui, na
# preparação do metadata, e não só no exportador) e a criação passa
# --public, porque o padrão do Kaggle é privado. Os arquivos vão todos
# na raiz do pacote, porque a CLI ignora subpastas no envio por padrão
# (--dir-mode skip); ver scripts/export_datasets.py.
# Depois da subida, o script roda a atualização de metadados da CLI
# (kaggle datasets metadata --update) sobre a mesma pasta: a criação e
# a nova versão NÃO aplicam a descrição dos arquivos nem os
# descritores de colunas do campo "resources" (na CLI 2.2.6 eles só
# servem para validar e escolher os arquivos do envio); quem aplica
# os dois é essa atualização separada. Se ela falhar, a publicação no
# Kaggle conta como falha, para nenhum metadado ficar para trás em
# silêncio.
# A atualização tem uma exigência que a subida não tem: o Kaggle
# valida as palavras-chave contra o catálogo de tags dele e devolve
# as fora do catálogo como ERRO, e a CLI sai com código 1 (na criação
# e na nova versão as mesmas palavras só geram um aviso de tags não
# adicionadas e o comando termina bem). Por isso, entre a subida e a
# atualização, a publicação regrava o metadata sem as palavras-chave
# rejeitadas conhecidas (PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO), e só
# para a atualização: a subida continua recebendo a lista completa
# do exportador.
# Hugging Face: usa huggingface_hub. O nome do usuário sai do próprio
# token (whoami), e o dataset é <usuario>/observatorio-de-taxas, criado
# se ainda não existir.
#
# Uso:
#   python scripts/publicar_datasets.py [--pacote build/dataset]
# ===========================================================================
import argparse
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

SLUG = "observatorio-de-taxas"

# Proveniência do dataset, o texto que está salvo no campo Sources da
# página do Kaggle (preenchido na interface em 28/12/2026). Ele vai
# regravado no metadata a cada publicação porque a atualização de
# metadados da CLI monta as configurações inteiras a partir do
# arquivo e manda "userSpecifiedSources" mesmo quando o campo falta
# (como texto vazio): sem esta garantia, a etapa apagaria a
# proveniência digitada na interface.
FONTES_KAGGLE = (
    "Dados de fontes oficiais brasileiras: séries temporais do "
    "Banco Central do Brasil (Sistema Gerenciador de Séries "
    "Temporais, SGS), taxas de juros de crédito do serviço de dados "
    "abertos do Banco Central e preços semanais de combustíveis da "
    "Agência Nacional do Petróleo (ANP). Coleta, organização e "
    "publicação pelo Observatório de Taxas "
    "(https://observatoriodetaxas.tec.br).")

# Palavras-chave do dataset-metadata.json que o Kaggle NÃO aceita na
# atualização de metadados. Evidência: a rodada 52377907576 do
# datasets-mensal.yml, de 28/12/2026, a primeira com a etapa de
# metadados, falhou com a resposta do Kaggle "The following keywords
# are invalid" listando exatamente estas sete. O mecanismo, conferido
# no código da CLI 2.2.6 (dataset_metadata_update): a atualização
# manda as palavras-chave no pedido e, se a resposta trouxer erros, a
# CLI os imprime e sai com código 1; já na criação e na nova versão
# as palavras fora do catálogo voltam no campo invalidTags da
# resposta e a CLI só imprime um aviso ("could not be added"), sem
# falhar. Das nove palavras atuais do exportador, as aceitas são só
# "economics" e "brazil". As sete abaixo nunca viraram tag do dataset
# (a subida sempre as descartou com aviso), então tirá-las do arquivo
# da atualização não perde nada que estivesse no ar; elas seguem na
# lista do exportador e no arquivo que a criação e a nova versão
# leem, e a remoção fica registrada aqui e no log da rodada, não é
# silenciosa. Se o Kaggle passar a aceitar alguma, basta tirar a
# palavra desta lista.
PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO = (
    "inflation",
    "interest rates",
    "open data",
    "banco central",
    "central bank",
    "fuel prices",
    "time series",
)


def preparar_metadata_kaggle(pacote, usuario):
    """Regrava o dataset-metadata.json do pacote para a publicação.

    O id precisa ser da conta dona do token (o pacote pode ter saído
    com o marcador do exportador) e o dataset é público: sem
    "isPrivate": false o Kaggle mantém o dataset privado, invisível
    para quem não é o dono. Garantir aqui, e não só no exportador,
    faz a correção valer também para um pacote montado por uma versão
    antiga do exportador. A proveniência (FONTES_KAGGLE) entra pela
    mesma razão: a atualização de metadados que roda depois da subida
    a relê do arquivo, e sem ela mandaria o campo vazio.
    """
    meta_path = Path(pacote) / "dataset-metadata.json"
    metadados = json.loads(meta_path.read_text(encoding="utf-8"))
    metadados["id"] = f"{usuario}/{SLUG}"
    metadados["isPrivate"] = False
    metadados["userSpecifiedSources"] = FONTES_KAGGLE
    meta_path.write_text(
        json.dumps(metadados, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return metadados


def filtrar_palavras_chave_para_atualizacao(pacote):
    """Regrava o dataset-metadata.json sem as palavras rejeitadas.

    Roda entre a subida (criação ou nova versão) e a atualização de
    metadados: a subida tolera as palavras fora do catálogo do
    Kaggle com um aviso, mas a atualização as recebe como erro e
    falha (ver PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO). Só as
    palavras-chave mudam; id, visibilidade, proveniência, resources
    e o resto do arquivo seguem como a preparação anterior deixou. O
    pacote é um artefato de build, refeito pelo exportador a cada
    rodada, então regravar o arquivo aqui não contamina a próxima
    publicação. As removidas são impressas no log da rodada.
    """
    meta_path = Path(pacote) / "dataset-metadata.json"
    metadados = json.loads(meta_path.read_text(encoding="utf-8"))
    atuais = metadados.get("keywords") or []
    removidas = [p for p in atuais
                 if p in PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO]
    if removidas:
        metadados["keywords"] = [
            p for p in atuais
            if p not in PALAVRAS_CHAVE_FORA_DA_ATUALIZACAO]
        meta_path.write_text(
            json.dumps(metadados, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        print("Kaggle: palavras-chave fora do arquivo da atualização "
              "de metadados, porque o Kaggle as rejeita nesse "
              "comando: " + ", ".join(removidas))
    return metadados


def ambiente_kaggle(usuario, credencial):
    """Monta o ambiente dos subprocessos da CLI do Kaggle.

    A CLI aceita a credencial em variáveis diferentes conforme o
    formato, e mistura dá erro: o token novo, de prefixo KGAT_, vai em
    KAGGLE_API_TOKEN e NÃO pode aparecer em KAGGLE_KEY, porque a CLI
    2.2.6 recusa ("API tokens starting with KGAT_ cannot be used as a
    legacy API key in KAGGLE_KEY"). A chave legada vai em KAGGLE_KEY,
    como sempre. Por isso o ambiente é montado explicitamente, sem
    herdar um KAGGLE_KEY que por acaso esteja no processo pai (o
    workflow expõe a credencial nos dois nomes; ver
    .github/workflows/datasets-mensal.yml).
    """
    env = {nome: valor for nome, valor in os.environ.items()
           if nome not in ("KAGGLE_KEY", "KAGGLE_API_TOKEN")}
    env["KAGGLE_USERNAME"] = usuario
    if credencial.startswith("KGAT_"):
        env["KAGGLE_API_TOKEN"] = credencial
    else:
        env["KAGGLE_KEY"] = credencial
    return env


def publicar_kaggle(pacote):
    usuario = os.environ.get("KAGGLE_USERNAME", "").strip()
    credencial = (os.environ.get("KAGGLE_KEY", "").strip()
                  or os.environ.get("KAGGLE_API_TOKEN", "").strip())
    if not usuario or not credencial:
        print("AVISO: credenciais do Kaggle não configuradas (defina "
              "KAGGLE_USERNAME e KAGGLE_KEY, ou KAGGLE_API_TOKEN). "
              "Publicação no Kaggle pulada (cadastre os secrets para "
              "ativar; ver desenvolvimento/DATASETS.md).")
        return True

    pacote = Path(pacote)
    preparar_metadata_kaggle(pacote, usuario)
    env = ambiente_kaggle(usuario, credencial)

    dataset_id = f"{usuario}/{SLUG}"
    status = subprocess.run(
        ["kaggle", "datasets", "status", dataset_id],
        capture_output=True, text=True, env=env)
    mensagem = f"Atualização mensal {date.today().isoformat()}"
    if status.returncode == 0:
        comando = ["kaggle", "datasets", "version", "-p", str(pacote),
                   "-m", mensagem]
        acao = "nova versão"
    else:
        # --public: sem ele a criação nasce privada, mesmo com o
        # "isPrivate": false no metadata.
        comando = ["kaggle", "datasets", "create", "-p", str(pacote),
                   "--public"]
        acao = "criação"
    print(f"Kaggle: publicando {acao} de {dataset_id} ...")
    resultado = subprocess.run(comando, capture_output=True, text=True,
                               env=env)
    print(resultado.stdout.strip())
    if resultado.returncode != 0:
        print(resultado.stderr.strip(), file=sys.stderr)
        print(f"ERRO: a publicação no Kaggle falhou ({acao}).",
              file=sys.stderr)
        return False

    # A subida não aplica tudo que o metadata declara: na CLI 2.2.6,
    # a criação e a nova versão mandam título, subtítulo, descrição e
    # palavras-chave, mas o campo "resources" só é usado para validar
    # os caminhos e escolher os arquivos do envio. A descrição de cada
    # arquivo e os descritores de colunas (schema.fields) só entram
    # pela atualização de metadados separada, que converte os
    # resources nas configurações do dataset. Sem esta etapa, as
    # ações pendentes "Add file information" e "Include column
    # descriptors" nunca fecham (visto em produção em 28/12/2026: o
    # subtítulo entrou na republicação e as duas ações continuaram
    # abertas, com a nota de usabilidade em 8,24).
    # Antes dela, o filtro de palavras-chave: a atualização é o único
    # comando que falha com palavra fora do catálogo do Kaggle (a
    # primeira rodada com a etapa, 52377907576 de 28/12/2026, subiu a
    # versão e morreu aqui). A subida acima leu o arquivo com a lista
    # completa; daqui em diante o arquivo carrega só as aceitas.
    filtrar_palavras_chave_para_atualizacao(pacote)
    print(f"Kaggle: atualizando os metadados de {dataset_id} ...")
    metadados = subprocess.run(
        ["kaggle", "datasets", "metadata", dataset_id,
         "-p", str(pacote), "--update"],
        capture_output=True, text=True, env=env)
    print(metadados.stdout.strip())
    if metadados.returncode != 0:
        print(metadados.stderr.strip(), file=sys.stderr)
        print("ERRO: a atualização de metadados do Kaggle falhou.",
              file=sys.stderr)
        return False
    print(f"Kaggle: ok, https://www.kaggle.com/datasets/{dataset_id}")
    return True


def publicar_huggingface(pacote):
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("AVISO: HF_TOKEN não configurado. Publicação no Hugging "
              "Face pulada (cadastre o secret para ativar; ver "
              "desenvolvimento/DATASETS.md).")
        return True

    try:
        from huggingface_hub import HfApi
    except ImportError:
        print("ERRO: huggingface_hub não instalado e HF_TOKEN está "
              "configurado.", file=sys.stderr)
        return False

    try:
        api = HfApi(token=token)
        usuario = api.whoami()["name"]
        repo_id = f"{usuario}/{SLUG}"
        print(f"Hugging Face: publicando em {repo_id} ...")
        api.create_repo(repo_id, repo_type="dataset", exist_ok=True)
        api.upload_folder(
            folder_path=str(pacote),
            repo_id=repo_id,
            repo_type="dataset",
            commit_message=f"Atualização mensal {date.today().isoformat()}",
        )
    except Exception as exc:  # token inválido, rede, cota: falha alto
        print(f"ERRO: a publicação no Hugging Face falhou: {exc}",
              file=sys.stderr)
        return False
    print(f"Hugging Face: ok, https://huggingface.co/datasets/{repo_id}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Publica o pacote de dataset no Kaggle e no "
                    "Hugging Face, pulando o que não tiver secret.")
    parser.add_argument("--pacote", default="build/dataset",
                        help="pasta do pacote (padrão: build/dataset)")
    args = parser.parse_args()
    if not Path(args.pacote).is_dir():
        print(f"ERRO: pacote não encontrado em {args.pacote}. Rode "
              "scripts/export_datasets.py antes.", file=sys.stderr)
        return 1
    resultados = [
        publicar_kaggle(args.pacote),
        publicar_huggingface(args.pacote),
    ]
    return 0 if all(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
