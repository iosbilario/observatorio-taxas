#!/usr/bin/env python3
# ===========================================================================
# publicar_datasets.py — Publica o pacote montado por export_datasets.py
# no Kaggle e no Hugging Face.
#
# Credenciais, só por variável de ambiente (nunca em arquivo do repo):
#   KAGGLE_USERNAME e KAGGLE_KEY   token de API do Kaggle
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


def preparar_metadata_kaggle(pacote, usuario):
    """Regrava o dataset-metadata.json do pacote para a publicação.

    O id precisa ser da conta dona do token (o pacote pode ter saído
    com o marcador do exportador) e o dataset é público: sem
    "isPrivate": false o Kaggle mantém o dataset privado, invisível
    para quem não é o dono. Garantir aqui, e não só no exportador,
    faz a correção valer também para um pacote montado por uma versão
    antiga do exportador.
    """
    meta_path = Path(pacote) / "dataset-metadata.json"
    metadados = json.loads(meta_path.read_text(encoding="utf-8"))
    metadados["id"] = f"{usuario}/{SLUG}"
    metadados["isPrivate"] = False
    meta_path.write_text(
        json.dumps(metadados, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return metadados


def publicar_kaggle(pacote):
    usuario = os.environ.get("KAGGLE_USERNAME", "").strip()
    chave = os.environ.get("KAGGLE_KEY", "").strip()
    if not usuario or not chave:
        print("AVISO: KAGGLE_USERNAME e/ou KAGGLE_KEY não configurados. "
              "Publicação no Kaggle pulada (cadastre os secrets para "
              "ativar; ver desenvolvimento/DATASETS.md).")
        return True

    pacote = Path(pacote)
    preparar_metadata_kaggle(pacote, usuario)

    dataset_id = f"{usuario}/{SLUG}"
    status = subprocess.run(
        ["kaggle", "datasets", "status", dataset_id],
        capture_output=True, text=True)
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
    resultado = subprocess.run(comando, capture_output=True, text=True)
    print(resultado.stdout.strip())
    if resultado.returncode != 0:
        print(resultado.stderr.strip(), file=sys.stderr)
        print(f"ERRO: a publicação no Kaggle falhou ({acao}).",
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
