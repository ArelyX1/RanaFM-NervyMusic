# Docs — uso de RanaFM-NervyMusic (CLI `rana`)

Un archivo por cosa: cómo usarlo y qué genera.

| Archivo | Cosa |
|---|---|
| [mapping-mixxx.md](mapping-mixxx.md) | El mapping `MIDI for light` de Mixxx (qué mensajes emite) |
| [midilink.md](midilink.md) | El binario Rust `midilink` (maestro y follower) |
| [mensajes.md](mensajes.md) | Qué MIDI viaja por el puente y qué se filtra |
| [source.md](source.md) | **Fuente de señales**: toggle Mixxx ↔ manual + emisión manual (todo el MIDI) |
| [relay.md](relay.md) | Relay UDP → MIDI (`rana relay` y el shim) |
| [set-tempo.md](set-tempo.md) | BPM manual (`rana set-tempo`) |
| [servicios.md](servicios.md) | Arrancar/detener pc1 y pc2 |
| [logs.md](logs.md) | Ver, filtrar por función (`--note`, `--bpm`…), seguir, limpiar y rotar los logs; **qué comandos van en el maestro y en los followers** |
| [deploy.md](deploy.md) | Copiar el repo a los followers, instalar el venv (PC A/PC B) e iniciar en cada PC |
| [diagnostico.md](diagnostico.md) | `status` y `doctor` |
| [scripts-legados.md](scripts-legados.md) | Equivalencia script ↔ comando CLI |
| [variables.md](variables.md) | Configuración de red: `.env` + variables `RANAFM_*` (sin IPs en el código) |

## Primera vez: configurar la red

```bash
cp .env.example .env    # y editar hosts/puertos/credenciales
python/.venv/bin/rana doctor   # comprueba que todo cuadra
```

## Flujo mínimo (los 3 comandos del día a día)

```bash
python/.venv/bin/rana services start pc1   # PC1: maestro
python/.venv/bin/rana services start pc2   # follower (uno por maquina)
python/.venv/bin/rana status               # ver que está corriendo
```

## Sin Mixxx: fuente manual (toggle)

```bash
python/.venv/bin/rana source manual            # Mixxx off, todo manual
python/.venv/bin/rana source note 69 100       # emitir señales a mano
python/.venv/bin/rana source mixxx             # volver a Mixxx
```

Detalle (lista de funciones, API, reglas): [source.md](source.md).
