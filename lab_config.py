"""Configuración portable para la práctica guiada (sin secretos)."""
from __future__ import annotations
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEFAULTS = {
    "broker_host": "127.0.0.1",
    "broker_port": 1883,
    "mqtt_topic": "lab/esp32/telemetry",
    "ethernet_adapter": "",
    "thingsboard_host": "mqtt.thingsboard.cloud",
    "thingsboard_port": 8883,
    "thingsboard_topic": "v1/devices/me/telemetry",
}
CONFIG_FILE = BASE / "configuracion_lab.json"
EXAMPLE_FILE = BASE / "configuracion_lab.example.json"


def load_config(path: Path | None = None) -> dict:
    """Carga configuracion_lab.json o, si falta, valores didácticos de ejemplo.

    Un fichero de configuración inválido interrumpe el arranque, en lugar de
    sustituir silenciosamente una dirección o un puerto erróneos.
    """
    config = DEFAULTS.copy()
    filename = Path(path) if path is not None else (CONFIG_FILE if CONFIG_FILE.exists() else EXAMPLE_FILE)
    if filename.exists():
        with filename.open(encoding="utf-8-sig") as fh:
            loaded = json.load(fh)
        if not isinstance(loaded, dict):
            raise ValueError(f"Se esperaba un objeto JSON en {filename}")
        unknown = set(loaded) - set(DEFAULTS)
        if unknown:
            raise ValueError(f"Claves desconocidas en configuracion: {', '.join(sorted(unknown))}")
        config.update(loaded)
    for key in ("broker_port", "thingsboard_port"):
        value = config[key]
        if type(value) is not int or not (1 <= value <= 65535):
            raise ValueError(f"{key} debe ser un entero entre 1 y 65535")
    for key in ("broker_host", "mqtt_topic", "thingsboard_host", "thingsboard_topic"):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f"{key} no puede estar vacio")
    if any(s in config["mqtt_topic"] for s in "#+"):
        raise ValueError("mqtt_topic debe ser un tema de publicacion sin comodines")
    if not isinstance(config["ethernet_adapter"], str):
        raise ValueError("ethernet_adapter debe ser un nombre o cadena vacia")
    return config
