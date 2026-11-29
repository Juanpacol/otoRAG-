"""Carga de settings.yaml; las rutas relativas se resuelven desde la raíz del repo o OTORAG_ROOT."""
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(os.environ.get("OTORAG_ROOT", Path(__file__).resolve().parents[3]))


@lru_cache
def load_settings() -> dict:
    with open(Path(__file__).with_name("settings.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # Permite comparar índices sin editar el yaml: OTORAG_INDEX_VERSION=v1 OTORAG_SECTIONS=1
    cfg["index_version"] = os.environ.get("OTORAG_INDEX_VERSION", cfg["index_version"])
    if "OTORAG_SECTIONS" in os.environ:
        cfg["chunking"]["sections"] = os.environ["OTORAG_SECTIONS"] == "1"
    return cfg


def path(key: str) -> Path:
    return ROOT / load_settings()["paths"][key]
