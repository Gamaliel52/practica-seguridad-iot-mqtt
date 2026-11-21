"""Motor de telemetría ESP32 virtual: no emula el procesador ESP32."""
from __future__ import annotations

import csv
import hashlib
import json
import random
import socket
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

BASE = Path(__file__).resolve().parent
LOG_DIR = BASE / "registros"
EXPORT_DIR = BASE / "evidencias"
LOG_DIR.mkdir(exist_ok=True)
EXPORT_DIR.mkdir(exist_ok=True)
TELEMETRY_FILE = LOG_DIR / "telemetria.jsonl"
EVENT_FILE = LOG_DIR / "eventos.jsonl"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def make_sample(sequence: int, boot_id: str, uptime: float,
                mode: str, manual_temp: float, manual_humidity: float) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "device_id": "ESP32-VIRTUAL-01",
        "timestamp_utc": now_iso(),
        "sequence": sequence,
        "boot_id": boot_id,
        "uptime_s": round(uptime, 1),
        "status": "ONLINE",
    }
    if mode == "Falla de sensor":
        payload.update({"temperature_c": None, "humidity_pct": None,
                        "sensor_error": "DHT22_READ_ERROR"})
    elif mode == "Manual":
        payload.update({"temperature_c": round(manual_temp, 2),
                        "humidity_pct": round(manual_humidity, 2),
                        "sensor_error": None})
    else:
        payload.update({"temperature_c": round(random.uniform(3.5, 5.5), 2),
                        "humidity_pct": round(random.uniform(61, 69), 2),
                        "sensor_error": None})
    return payload


def network_interfaces() -> list[dict[str, Any]]:
    result = []
    try:
        status = psutil.net_if_stats()
        for name, entries in psutil.net_if_addrs().items():
            ipv4s = [a.address for a in entries
                     if a.family == socket.AF_INET and not a.address.startswith("127.")]
            if not ipv4s:
                continue
            lower = name.lower()
            if any(s in lower for s in ("wi-fi", "wifi", "wlan", "wireless")):
                kind = "Wi-Fi"
            elif any(s in lower for s in ("ethernet", "eth", "en0")):
                kind = "Ethernet"
            else:
                kind = "Otro"
            result.append({"name": name, "ip": ipv4s[0], "type": kind,
                           "up": bool(status.get(name) and status[name].isup)})
    except Exception:
        pass
    result.sort(key=lambda x: (not x["up"], {"Ethernet": 0, "Wi-Fi": 1}.get(x["type"], 2), x["name"]))
    return result


def ipv4_for(kind: str, preferred_name: str | None = None) -> str:
    """Obtiene IPv4 por clase; si se indica interfaz, NO elige otra por error.

    Esto evita publicar accidentalmente la IP de VirtualBox/WSL como Ethernet.
    """
    items = network_interfaces()
    if preferred_name and preferred_name.strip():
        for item in items:
            if item["up"] and item["name"].casefold() == preferred_name.strip().casefold():
                return item["ip"]
        return "No detectada"
    for item in items:
        if item["type"] == kind and item["up"]:
            return item["ip"]
    return "No detectada"


def export_evidence() -> tuple[Path, Path, Path, int]:
    """Exporta el registro actual a JSON y CSV, calcula SHA-256 de ambos archivos.

    Estos hashes sirven como manifiesto de adquisición; NO protegen los registros
    fuente contra modificaciones anteriores a la exportación.
    """
    data = []
    if TELEMETRY_FILE.exists():
        for line in TELEMETRY_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip():
                data.append(json.loads(line))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    json_path = EXPORT_DIR / f"telemetria_{stamp}.json"
    csv_path = EXPORT_DIR / f"telemetria_{stamp}.csv"
    hash_path = EXPORT_DIR / f"manifiesto_{stamp}.sha256.txt"
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    columns = ["device_id", "timestamp_utc", "sequence", "boot_id", "uptime_s",
               "temperature_c", "humidity_pct", "status", "sensor_error"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fp:
        writer = csv.DictWriter(fp, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)
    lines = [
        f"FECHA_UTC: {now_iso()}",
        f"REGISTROS: {len(data)}",
        "SHA-256 de archivos exportados (no sustituye custodia externa):",
    ]
    for path in (json_path, csv_path):
        lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")
    hash_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, csv_path, hash_path, len(data)