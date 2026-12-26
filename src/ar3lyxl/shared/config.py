"""Configuracion central del proyecto.

Todas las rutas, hosts y puertos por defecto viven aqui; se pueden sobreescribir
con variables de entorno con prefijo ``AR3LYXL_`` (p.ej. ``AR3LYXL_PC2_HOST``).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# repo_root por defecto: este archivo vive en <repo>/src/ar3lyxl/shared/config.py
_DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Ajustes del puente (env prefix AR3LYXL_, archivo .env opcional)."""

    model_config = SettingsConfigDict(
        env_prefix="AR3LYXL_",
        env_file=".env",
        extra="ignore",
    )

    # --- red ---
    pc1_host: str = "192.168.100.14"
    pc2_host: str = "192.168.100.10"

    # SETTEMPO: puerto de control UDP del midilink maestro (PC1)
    tempo_host: str = "192.168.100.14"
    tempo_port: int = 9001
    tempo_min_bpm: float = 10.0
    tempo_max_bpm: float = 500.0
    # Timeout de respuesta de los comandos de control (SETTEMPO/SOURCE)
    ctl_timeout: float = 2.0

    # Relay UDP -> MIDI (PC2)
    relay_bind: str = "0.0.0.0"
    relay_port: int = 5006
    relay_midi_port: str = "MIDILink input:Link"
    udp_target_pc2: str = "192.168.100.10:5006"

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

    # --- deploy a PC2 ---
    deploy_user: str = "arelyxl"
    deploy_password: str = "elmomero123"
    deploy_remote_dir: str = "~/Downloads/Repos"

    # --- Mixxx ---
    mixxx_mapping_dst: Path = Field(
        default=Path("/usr/share/mixxx/controllers/Midi_for_light-scripts.js")
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Singleton de configuracion (cacheado por proceso)."""
    return Settings()
