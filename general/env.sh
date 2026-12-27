#!/bin/bash
# Carga la config del repo (.env) y la deja con el prefijo nuevo RANAFM_*.
#
# Los .env antiguos (AR3LYXL_*) siguen funcionando: aqui se copian como
# RANAFM_* si la variable nueva no esta definida, sin pisar lo que ya venga
# del entorno (precedencia: shell > .env > defectos).
#
# Uso desde un script de general/:
#   REPO="$(cd "$(dirname "$0")/.." && pwd)"
#   . "$REPO/general/env.sh"

_env_repo="${REPO:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"

if [ -f "$_env_repo/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$_env_repo/.env"
  set +a
fi

# Alias legado AR3LYXL_X -> RANAFM_X (solo si RANAFM_X no esta definida)
for _v in $(compgen -v AR3LYXL_ 2>/dev/null); do
  _nv="RANAFM_${_v#AR3LYXL_}"
  if ! declare -p "$_nv" >/dev/null 2>&1; then
    printf -v "$_nv" '%s' "${!_v}"
    export "$_nv"
  fi
done
unset _v _nv _env_repo
