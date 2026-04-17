from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any


DEFAULT_CONFIG_PATH = Path("config.json")
FALLBACK_CONFIG_PATH = Path("config.example.json")


def load_config(config_path: Path | str = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    path = Path(config_path)
    if not path.exists():
        if FALLBACK_CONFIG_PATH.exists():
            logging.warning("config.json missing, using config.example.json defaults.")
            path = FALLBACK_CONFIG_PATH
        else:
            raise FileNotFoundError("No config file found. Create config.json from config.example.json.")
    return json.loads(path.read_text(encoding="utf-8"))


def ensure_output_dir(config: dict[str, Any]) -> Path:
    output_dir = Path(config["runtime"]["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir

