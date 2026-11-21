"""Observa mensajes MQTT de la práctica sin publicarlos ni guardarlos."""
from __future__ import annotations
import argparse
import json
import sys
import threading
import time
from lab_config import load_config
import paho.mqtt.client as mqtt


def main() -> int:
    cfg = load_config()
    parser = argparse.ArgumentParser(description="Verificar recepción MQTT del laboratorio")
    parser.add_argument("--broker", default=cfg["broker_host"])
    parser.add_argument("--puerto", type=int, default=cfg["broker_port"])
    parser.add_argument("--tema", default=cfg["mqtt_topic"])
    parser.add_argument("--mensajes", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    if not 1 <= args.mensajes <= 10000 or not 1 <= args.timeout <= 86400:
        parser.error("mensajes y timeout deben ser positivos dentro de limites razonables")
    done = threading.Event()
    count = 0
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"[ERROR] Broker rechazo la conexion: {reason_code}", flush=True)
            done.set()
        else:
            c.subscribe(args.tema, qos=1)
            print(f"[ESCUCHANDO] {args.broker}:{args.puerto}, tema={args.tema}", flush=True)

    def on_message(c, userdata, message):
        nonlocal count
        count += 1
        try:
            payload = json.loads(message.payload.decode("utf-8"))
            print(f"{count}/{args.mensajes} secuencia={payload.get('sequence')} "
                  f"temperatura={payload.get('temperature_c')} humedad={payload.get('humidity_pct')} "
                  f"boot_id={payload.get('boot_id')}", flush=True)
        except (ValueError, UnicodeDecodeError, AttributeError):
            print(f"{count}/{args.mensajes} mensaje no interpretable como objeto JSON", flush=True)
        if count >= args.mensajes:
            done.set()

    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect(args.broker, args.puerto, keepalive=60)
        client.loop_start()
        if not done.wait(args.timeout):
            print("[TIEMPO AGOTADO] No llegaron todos los mensajes", file=sys.stderr)
            return 2
        return 0 if count >= args.mensajes else 1
    except (OSError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    raise SystemExit(main())
