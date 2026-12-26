# Scripts legados (`general/`) ↔ comando CLI

Los scripts siguen funcionando igual (y leen el mismo `.env` que la CLI, sin IPs hardcodeadas); la CLI hace lo mismo sin bloquear en el `tail -f`. Elige uno.

| Script | Equivalente CLI | Nota |
|---|---|---|
| `INICIAR_PC_A.sh` | `rana services start pc1` | el script deja un `tail -f` en la terminal |
| `INICIAR_PC_B.sh` | `rana services start pc2` | ambos arrancan midilink + relay + CAP_LOG |
| `APAGAR_PC_A.sh` | `rana services stop pc1` | mata lo mismo |
| `APAGAR_PC_B.sh` | `rana services stop pc2` | |
| `SETTEMPO.sh <bpm>` | `rana set-tempo <bpm>` | mismo UDP al :9001 |
| `FUENTE.sh manual\|mixxx\|status` | `rana source manual\|mixxx\|status` | toggle de la fuente (ver [source.md](source.md)) |
| `DEPLOY_PC_B.sh` | `rana deploy` | la CLI además prepara el venv remoto |
| `VER_LOG_A.sh` | `rana logs follow a` | tail del log `a` |
| `VER_LOG_B.sh` | `rana logs follow b` | tail del log `b` |
| `VER_LOG_RECV_B.sh` | `rana logs follow udp` | tail del log del relay |
| `CAP_LOG.sh` | (lo lanza `services start`) | trunca logs a 5 MB cada 60 s |
| `INSTALAR_MIXXX_PC1.sh` | (sin CLI) | instala el mapping; requiere sudo |

Scripts sin equivalente CLI: `INSTALAR_MIXXX_PC1.sh` (se usa una vez).

Para filtrar un log a mano: `tail -f /tmp/midilink_b.log | grep --line-buffered peers`.
