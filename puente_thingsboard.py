"""Puente real entre broker MQTT Ethernet y ThingsBoard MQTT/TLS.

Ejecutar en el equipo que tenga acceso al broker LAN y a Internet por Wi-Fi.
Las tramas publicadas por un atacante al broker podrán ser reenviadas y
quedarán registradas como *datos recibidos*, no como hechos verificados.
"""
import argparse
import getpass
import json
import os
import ssl
import sys
import threading
import time
from pathlib import Path
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from lab_config import load_config

BASE = Path(__file__).resolve().parent
RECEIVED = BASE / "registros" / "mensajes_recibidos_en_broker.jsonl"
RECEIVED.parent.mkdir(exist_ok=True)


def main():
    cfg = load_config()
    parser = argparse.ArgumentParser(description="Puente Ethernet MQTT -> ThingsBoard Cloud")
    parser.add_argument("--broker", default=cfg["broker_host"], help="IP del Mosquitto en Ethernet")
    parser.add_argument("--puerto", type=int, default=cfg["broker_port"])
    parser.add_argument("--tema", default=cfg["mqtt_topic"])
    parser.add_argument("--cloud", default=cfg["thingsboard_host"])
    args = parser.parse_args()
    token = os.getenv("TB_TOKEN") or getpass.getpass("Token del dispositivo ThingsBoard (no se guarda): ")
    if not token.strip():
        sys.exit("Se requiere el token de ThingsBoard")

    cloud_ready = threading.Event()
    cloud = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="lab-bridge-cloud")
    cloud.username_pw_set(token.strip())
    cloud.tls_set_context(ssl.create_default_context())

    def on_cloud_connect(client, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            cloud_ready.set()
            print("[TB] Conectado mediante MQTT/TLS", flush=True)
        else:
            cloud_ready.clear()
            print(f"[TB] Rechazado: {reason_code}", flush=True)

    def on_cloud_disconnect(client, userdata, flags, reason_code, properties):
        cloud_ready.clear()
        print(f"[TB] Desconectado: {reason_code}", flush=True)

    cloud.on_connect = on_cloud_connect
    cloud.on_disconnect = on_cloud_disconnect
    cloud.connect_async(args.cloud, cfg["thingsboard_port"], 60)
    cloud.loop_start()

    local = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"lab-bridge-local-{os.getpid()}")

    def on_local_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"[LAN] Broker rechazó conexión: {reason_code}", flush=True)
        else:
            client.subscribe(args.tema, qos=1)
            print(f"[LAN] Escuchando {args.broker}:{args.puerto} topic={args.tema}", flush=True)

    def on_local_message(client, userdata, message):
        try:
            data = json.loads(message.payload.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Se esperaba objeto JSON")
        except (UnicodeDecodeError, ValueError) as exc:
            print(f"[IGNORADO] mensaje que no es JSON válido: {exc}", flush=True)
            return
        cloud_available = cloud_ready.is_set()
        publish_rc = None
        if cloud_available:
            publish_rc = int(cloud.publish("v1/devices/me/telemetry", json.dumps(data), qos=1).rc)
        evidence = {"received_at_utc": datetime.now(timezone.utc).isoformat(),
                    "topic": message.topic, "payload": data,
                    "cloud_conectado": cloud_available,
                    "codigo_envio_mqtt": publish_rc,
                    "nota": "El código 0 significa encolado; NO certifica recepción final."}
        with RECEIVED.open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(evidence, ensure_ascii=False, sort_keys=True) + "\n")
        if cloud_available:
            print(f"[PUENTE] secuencia={data.get('sequence', '?')} encolado cloud rc={publish_rc}", flush=True)
        else:
            print("[SIN INTERNET/TB] Mensaje registrado en archivo; NO se reenviará automáticamente", flush=True)

    local.on_connect = on_local_connect
    local.on_message = on_local_message
    local.connect_async(args.broker, args.puerto, 60)
    local.loop_start()
    print("Puente iniciado. Pulsa Ctrl+C para terminar.", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        local.disconnect()
        local.loop_stop()
        cloud.disconnect()
        cloud.loop_stop()
        print("Puente detenido", flush=True)


if __name__ == "__main__":
    main()