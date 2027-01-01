#!/usr/bin/env bash
# ============================================================================
# push_snapshot.sh — Empurra o commit de snapshot do monitor com recuperação
# de corrida.
#
# A coleta leva minutos. Se a main anda no meio (merge de PR, por exemplo),
# o push direto é rejeitado (non-fast-forward) e a coleta daquela rodada se
# perde — aconteceu em 22/12/2026, quando o merge do PR #220 caiu durante a
# coleta das 13h17. Aqui, a cada rejeição: busca a main nova, rebaseia o
# commit de snapshot sobre ela e tenta de novo (até 3 tentativas).
#
# Os arquivos do snapshot são gerados (data/ e CHANGELOG.md,
# regenerados a cada coleta), então conflito de rebase neles se resolve a
# favor do snapshot sendo reaplicado (-X theirs; durante o rebase, "theirs"
# é o commit reaplicado), nunca a favor da main.
#
# Uso: rodar no repositório, com o commit de snapshot já criado no HEAD.
# O push e o fetch passam por scripts/git_autenticado.sh, que usa o
# GITHUB_TOKEN do env do step (o checkout não grava credencial).
# Saída: 0 = push concluído; 1 = não conseguiu em 3 tentativas.
# ============================================================================
set -u
GIT_AUT="$(dirname "$0")/git_autenticado.sh"

for tentativa in 1 2 3; do
  if bash "$GIT_AUT" push; then
    exit 0
  fi
  echo "push rejeitado (tentativa $tentativa/3): buscando a main nova e rebaseando o snapshot..."
  bash "$GIT_AUT" fetch origin main || exit 1
  if ! git rebase -X theirs FETCH_HEAD; then
    # A estratégia não resolveu tudo sozinha (ex.: arquivo alterado no
    # snapshot e apagado na main). Nos caminhos ainda em conflito, vale a
    # versão do commit sendo reaplicado.
    git diff --name-only --diff-filter=U | while IFS= read -r arq; do
      git checkout --theirs -- "$arq" 2>/dev/null && git add -- "$arq" || git rm -q -- "$arq"
    done
    if ! GIT_EDITOR=true git rebase --continue; then
      git rebase --abort
      echo "rebase falhou na tentativa $tentativa; o próximo ciclo tenta de novo."
    fi
  fi
done

echo "push não concluído após 3 tentativas."
exit 1
