"""Configuracion central del proyecto.

Rutas, puertos y demas parametros por defecto viven aqui. La RED no va
hardcodeada en el codigo: hosts y followers se leen de ``.env`` (copia
``.env.example``) o de variables de entorno con prefijo ``RANAFM_``
(p.ej. ``RANAFM_PC1_HOST``, ``RANAFM_UDP_TARGETS``).

El prefijo anterior ``AR3LYXL_*`` sigue aceptandose como alias (ver
``_migrate_legacy_env``), asi los ``.env`` viejos de PC1/followers no se
rompen al actualizar.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# repo_root por defecto: este archivo vive en <repo>/src/rana/shared/config.py
_DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]

# Prefijo canonico y alias legado (el proyecto se renombro).
ENV_PREFIX = "RANAFM_"
LEGACY_PREFIX = "AR3LYXL_"


def _migrate_legacy_env() -> None:
    """Normaliza ``AR3LYXL_*`` -> ``RANAFM_*`` antes de leer la config.

    - Variables del shell: se copian a la forma nueva si falta la nueva.
    - ``.env`` viejo: sus claves ``AR3LYXL_*`` se exportan como ``RANAFM_*``
      si falta la nueva (pydantic solo mira el prefijo nuevo).

    La precedencia no cambia: shell > .env > defectos, porque todo va por
    ``os.environ.setdefault`` (nunca pisa lo que ya esta definido).
    """
    for key in list(os.environ):
        if key.startswith(LEGACY_PREFIX):
            os.environ.setdefault(
                ENV_PREFIX + key[len(LEGACY_PREFIX) :], os.environ[key]
            )
    try:
        lines = (_DEFAULT_REPO_ROOT / ".env").read_text(
            encoding="utf-8", errors="replace"
        ).splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key.startswith(LEGACY_PREFIX):
            continue
        os.environ.setdefault(
            ENV_PREFIX + key[len(LEGACY_PREFIX) :],
            value.strip().strip('"').strip("'"),
        )


class ConfigError(RuntimeError):
    """Falta configuracion de red (ver .env.example)."""


def _csv(value: object) -> list[str]:
    """``"a, b"`` -> ``["a", "b"]`` (acepta listas ya parseadas)."""
    if value is None:
        return []
    if isinstance(value, str):
        return [p.strip() for p in value.split(",") if p.strip()]
    return [str(v) for v in value]  # type: ignore[arg-type]


class Settings(BaseSettings):
    """Ajustes del puente (env prefix RANAFM_, archivo .env en la raiz)."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=_DEFAULT_REPO_ROOT / ".env",
        extra="ignore",
    )

    # --- red (sin IPs en el codigo: van en .env / RANAFM_*) ---
    # IP del maestro (PC1). Sin ella, los comandos de red avisan.
    pc1_host: str = ""
    # N followers a los que el maestro reenvia el MIDI crudo: "host:puerto"
    # separados por coma (RANAFM_UDP_TARGETS=host1:5006,host2:5006).
    udp_targets: Annotated[list[str], NoDecode] = []
    # Override del maestro para set-tempo/source (opcional; defecto pc1_host)
    tempo_host: str = ""
    # Destinos de `rana deploy` (opcional; defecto: hosts de udp_targets)
    deploy_hosts: Annotated[list[str], NoDecode] = []

    # SETTEMPO: puerto de control UDP del midilink maestro
    tempo_port: int = 9001
    tempo_min_bpm: float = 10.0
    tempo_max_bpm: float = 500.0
    # Timeout de respuesta de los comandos de control (SETTEMPO/SOURCE)
    ctl_timeout: float = 2.0

    # Relay UDP -> MIDI (cada follower escucha en su propia maquina)
    relay_bind: str = "0.0.0.0"
    relay_port: int = 5006
    relay_midi_port: str = "MIDILink input:Link"

    # --- binarios y scripts ---
    repo_root: Path = Field(default=_DEFAULT_REPO_ROOT)
    midilink_bin_pc1: Path = Field(
        default=_DEFAULT_REPO_ROOT / "pc1/midilink/target/release/midilink"
    )
    midilink_bin_pc2: Path = Field(default=_DEFAULT_REPO_ROOT / "pc2/midilink")
    general_dir: Path = Field(default=_DEFAULT_REPO_ROOT / "general")
    mapping_js: Path = Field(
        default=_DEFAULT_REPO_ROOT / "pc1/Midi_for_light-scripts.js"
    )
    mapping_installed: Path = Field(
        default=Path("/usr/share/mixxx/controllers/Midi_for_light-scripts.js")
    )
    legacy_relay_shim: Path = Field(
        default=_DEFAULT_REPO_ROOT / "pc2/recv_midi_udp.py"
    )

    # --- logs (tmpfs /tmp: siempre con tope de tamano) ---
    log_a: Path = Field(default=Path("/tmp/midilink_a.log"))
    log_b: Path = Field(default=Path("/tmp/midilink_b.log"))
    log_udp: Path = Field(default=Path("/tmp/midilink_udp_recv.log"))
    log_max_bytes: int = 5 * 1024 * 1024

    # --- deploy a los followers (credenciales desde .env, no del codigo) ---
    deploy_user: str = "arelyxl"
    deploy_password: str = ""
    deploy_remote_dir: str = "~/Downloads/Repos"

    # --- Mixxx ---
    mixxx_mapping_dst: Path = Field(
        default=Path("/usr/share/mixxx/controllers/Midi_for_light-scripts.js")
    )

    @field_validator("udp_targets", "deploy_hosts", mode="before")
    @classmethod
    def _parse_csv(cls, value: object) -> list[str]:
        return _csv(value)

    # ---------------------------------------------------- helpers de red
    @property
    def follower_hosts(self) -> list[str]:
        """Hosts (sin puerto) de los followers configurados."""
        return [t.rsplit(":", 1)[0] for t in self.udp_targets]

    @property
    def deploy_targets(self) -> list[str]:
        """Hosts a desplegar: RANAFM_DEPLOY_HOSTS o los de RANAFM_UDP_TARGETS."""
        return self.deploy_hosts or self.follower_hosts

    @property
    def ctl_host(self) -> str:
        """Maestro al que apuntan set-tempo/source (TEMPO_HOST o PC1_HOST)."""
        return self.tempo_host or self.pc1_host

    def require_ctl_host(self) -> str:
        if not self.ctl_host:
            raise ConfigError(
                "Falta el host del maestro: define RANAFM_PC1_HOST "
                "(cp .env.example .env y ajusta la red)"
            )
        return self.ctl_host

    def require_udp_targets(self) -> str:
        """Lista CSV para --udp-target (valida que haya al menos 1 follower)."""
        if not self.udp_targets:
            raise ConfigError(
                "Sin followers: define RANAFM_UDP_TARGETS en .env "
                "(p.ej. follower1:5006,follower2:5006; "
                "cp .env.example .env)"
            )
        return ",".join(self.udp_targets)

    def require_deploy_targets(self) -> list[str]:
        if not self.deploy_targets:
            raise ConfigError(
                "Sin destinos de deploy: define RANAFM_DEPLOY_HOSTS "
                "o RANAFM_UDP_TARGETS en .env (cp .env.example .env)"
            )
        return self.deploy_targets

    def require_deploy_password(self) -> str:
        if not self.deploy_password:
            raise ConfigError(
                "Falta RANAFM_DEPLOY_PASSWORD en .env (cp .env.example .env)"
            )
        return self.deploy_password


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton de configuracion (cacheado por proceso)."""
    _migrate_legacy_env()
    return Settings()
