"""Permite `python -m rana` como alternativa al console-script `rana`."""

from rana.cli.main import app

if __name__ == "__main__":
    app()
