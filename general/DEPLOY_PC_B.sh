#!/bin/bash
# Copia este repo completo a los followers (N). Uso: bash general/DEPLOY_PC_B.sh [host]
# Host y credenciales salen de .env (AR3LYXL_DEPLOY_*): sin valores hardcodeados.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$REPO/.env" ] && set -a && . "$REPO/.env" && set +a

HOST="${1:-${AR3LYXL_DEPLOY_HOSTS%%,*}}"
USER="${AR3LYXL_DEPLOY_USER:-$USER}"
if [ -z "$HOST" ] || [ -z "$AR3LYXL_DEPLOY_PASSWORD" ]; then
  echo "Faltan AR3LYXL_DEPLOY_HOSTS / AR3LYXL_DEPLOY_PASSWORD en .env (cp .env.example .env)" >&2
  exit 2
fi

export SSHPASS="$AR3LYXL_DEPLOY_PASSWORD"
sshpass -e ssh -o StrictHostKeyChecking=no "$USER@$HOST" "mkdir -p ~/Downloads/Repos"
sshpass -e scp -r -o StrictHostKeyChecking=no "$REPO" "$USER@$HOST:~/Downloads/Repos/"
echo "Repo copiado a $USER@$HOST:~/Downloads/Repos/AR3LYXL"
