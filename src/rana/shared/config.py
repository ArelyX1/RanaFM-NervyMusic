"""Configuracion central del proyecto.

Rutas, puertos y demas parametros por defecto viven aqui. La RED no va
hardcodeada en el codigo: hosts y followers se leen de ``.env`` (copia
``.env.example``) o de variables de entorno con prefijo ``AR3LYXL_``
(p.ej. ``AR3LYXL_PC1_HOST``, ``AR3LYXL_UDP_TARGETS``).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# repo_root por defecto: este archivo vive en <repo>/src/rana/shared/config.py
_DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]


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
    """Ajustes del puente (env prefix AR3LYXL_, archivo .env en la raiz)."""

    model_config = SettingsConfigDict(
        env_prefix="AR3LYXL_",
        env_file=_DEFAULT_REPO_ROOT / ".env",
        extra="ignore",
    )

    # --- red (sin IPs en el codigo: van en .env / AR3LYXL_*) ---
    # IP del maestro (PC1). Sin ella, los comandos de red avisan.
    pc1_host: str = ""
    # N followers a los que el maestro reenvia el MIDI crudo: "host:puerto"
    # separados por coma (AR3LYXL_UDP_TARGETS=host1:5006,host2:5006).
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
        """Hosts a desplegar: AR3LYXL_DEPLOY_HOSTS o los de AR3LYXL_UDP_TARGETS."""
        return self.deploy_hosts or self.follower_hosts

    @property
    def ctl_host(self) -> str:
        """Maestro al que apuntan set-tempo/source (TEMPO_HOST o PC1_HOST)."""
        return self.tempo_host or self.pc1_host

    def require_ctl_host(self) -> str:
        if not self.ctl_host:
            raise ConfigError(
                "Falta el host del maestro: define AR3LYXL_PC1_HOST "
                "(cp .env.example .env y ajusta la red)"
            )
        return self.ctl_host

    def require_udp_targets(self) -> str:
        """Lista CSV para --udp-target (valida que haya al menos 1 follower)."""
        if not self.udp_targets:
            raise ConfigError(
                "Sin followers: define AR3LYXL_UDP_TARGETS en .env "
                "(p.ej. follower1:5006,follower2:5006; "
                "cp .env.example .env)"
            )
        return ",".join(self.udp_targets)

    def require_deploy_targets(self) -> list[str]:
        if not self.deploy_targets:
            raise ConfigError(
                "Sin destinos de deploy: define AR3LYXL_DEPLOY_HOSTS "
                "o AR3LYXL_UDP_TARGETS en .env (cp .env.example .env)"
            )
        return self.deploy_targets

    def require_deploy_password(self) -> str:
        if not self.deploy_password:
            raise ConfigError(
                "Falta AR3LYXL_DEPLOY_PASSWORD en .env (cp .env.example .env)"
            )
        return self.deploy_password


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton de configuracion (cacheado por proceso)."""
    return Settings()
