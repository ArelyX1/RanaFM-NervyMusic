#!/bin/bash
# Copia este repo completo a los followers (N). Uso: bash general/DEPLOY_PC_B.sh [host]
# Host y credenciales salen de .env (RANAFM_DEPLOY_*): sin valores hardcodeados.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO/general/env.sh"   # .env + alias AR3LYXL_* -> RANAFM_*

HOST="${1:-${RANAFM_DEPLOY_HOSTS%%,*}}"
USER="${RANAFM_DEPLOY_USER:-$USER}"
if [ -z "$HOST" ] || [ -z "$RANAFM_DEPLOY_PASSWORD" ]; then
  echo "Faltan RANAFM_DEPLOY_HOSTS / RANAFM_DEPLOY_PASSWORD en .env (cp .env.example .env)" >&2
  exit 2
fi

export SSHPASS="$RANAFM_DEPLOY_PASSWORD"
sshpass -e ssh -o StrictHostKeyChecking=no "$USER@$HOST" "mkdir -p ~/Downloads/Repos"
sshpass -e scp -r -o StrictHostKeyChecking=no "$REPO" "$USER@$HOST:~/Downloads/Repos/"
echo "Repo copiado a $USER@$HOST:~/Downloads/Repos/$(basename "$REPO")"
