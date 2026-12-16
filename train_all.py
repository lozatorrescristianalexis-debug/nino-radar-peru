"""Entrena y registra los modelos activos para ambos niveles territoriales."""

from pathlib import Path

from nino_radar.pipelines.train import train

if __name__ == "__main__":
    train(Path(__file__).resolve().parent)
