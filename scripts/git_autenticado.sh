#!/usr/bin/env bash
# ============================================================================
# git_autenticado.sh — Roda um comando git com o GITHUB_TOKEN só nele.
#
# Os workflows que commitam fazem checkout com persist-credentials: false,
# então o token não fica gravado no .git/config para todos os steps (e para
# todo código de terceiros que roda neles). Quem precisa empurrar passa o
# token no env do próprio step e chama este script, que entrega o token ao
# git só durante aquele comando, no mesmo cabeçalho que o actions/checkout
# usaria. Sem GITHUB_TOKEN no ambiente, roda o git puro (uso local).
#
# Uso: bash scripts/git_autenticado.sh <argumentos do git>
#   ex.: bash scripts/git_autenticado.sh push
#        bash scripts/git_autenticado.sh -C "$W" push origin HEAD:refs/heads/x
# ============================================================================
set -u

if [ -n "${GITHUB_TOKEN:-}" ]; then
  basico=$(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 | tr -d '\n')
  exec git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic ${basico}" "$@"
fi
exec git "$@"
