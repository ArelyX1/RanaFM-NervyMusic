"""Logging de la capa CLI (structlog + rich).

El nucleo de capacidades (p.ej. relay) usa ``logging`` stdlib para poder correr
en la python3 de sistema del follower sin dependencias extra; structlog es un
detalle de la CLI.
"""

from __future__ import annotations

import logging

import structlog


def setup_logging(verbose: bool = False) -> None:
    """Configura structlog para la CLI: nivel DEBUG con -v, INFO por defecto."""
    level = logging.DEBUG if verbose else logging.INFO

    logging.basicConfig(
        level=level,
        format="%(message)s",
        force=True,
    )

    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=False),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
