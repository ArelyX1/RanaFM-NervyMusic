#!/bin/bash
# Copia este repo completo a PC2. Uso: bash general/DEPLOY_PC_B.sh [ip_pc2=192.168.100.10]
REPO="$(cd "$(dirname "$0")/.." && pwd)"
HOST="${1:-192.168.100.10}"
export SSHPASS=elmomero123
sshpass -e ssh -o StrictHostKeyChecking=no "arelyxl@$HOST" "mkdir -p ~/Downloads/Repos"
sshpass -e scp -r -o StrictHostKeyChecking=no "$REPO" "arelyxl@$HOST:~/Downloads/Repos/"
echo "Repo copiado a arelyxl@$HOST:~/Downloads/Repos/AR3LYXL"
