#!/usr/bin/env python3
"""Una inyeccion MQTT controlada para el laboratorio ESP32 de Gamaliel.

NO explota ThingsBoard ni usa tokens. Publica una lectura de prueba en el broker
MQTT temporal de la red Ethernet. El puente de Gamaliel puede retransmitirla.
"""
import argparse
import hashlib
import ipaddress
import json
import socket
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    import paho.mqtt.client as mqtt
except ImportError:
    sys.exit('Falta paho-mqtt. Ejecuta: python3 -m pip install paho-mqtt (mejor dentro de venv).')

TOPIC = 'lab/esp32/telemetry'
LOG = Path(__file__).resolve().parent / 'evidencia_jessica.jsonl'

def fecha():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

def main():
    p = argparse.ArgumentParser(description='Inyeccion autorizada de telemetria MQTT en switch de laboratorio')
    p.add_argument('--host', default='192.168.50.10', help='Broker de Gamaliel por Ethernet')
    p.add_argument('--port', type=int, default=1883)
    p.add_argument('--temperatura', type=float, default=45.0)
    p.add_argument('--humedad', type=float, default=10.0)
    p.add_argument('--sequence', type=int, default=9001)
    a = p.parse_args()
    ip = ipaddress.ip_address(a.host)
    if not ip.is_private or ip.is_loopback or a.port != 1883:
        p.error('Esta prueba solo usa broker privado IPv4 en puerto 1883.')
    if not (-40 <= a.temperatura <= 125 and 0 <= a.humedad <= 100):
        p.error('Temperatura o humedad fuera del rango de prueba.')

    message = {
        'device_id': 'ESP32-VIRTUAL-01',
        'timestamp_utc': fecha(),
        'sequence': a.sequence,
        'boot_id': 'JESSI-LAB',
        'uptime_s': 0.0,
        'status': 'ONLINE',
        'temperature_c': a.temperatura,
        'humidity_pct': a.humedad,
        'lab_origin': 'INYECCION_AUTORIZADA_JESSICA',
    }
    payload = json.dumps(message, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    sha = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    connected = threading.Event()
    failure = []
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='jessi-lab-' + uuid.uuid4().hex[:8])

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            failure.append(str(reason_code))
        connected.set()

    client.on_connect = on_connect
    try:
        with socket.create_connection((a.host, a.port), timeout=5):
            pass
        client.connect(a.host, a.port, 30)
        client.loop_start()
        if not connected.wait(7):
            sys.exit('No se recibio CONNACK de Mosquitto.')
        if failure:
            sys.exit('Mosquitto rechazo la conexion: ' + failure[0])
        info = client.publish(TOPIC, payload, qos=1, retain=False)
        info.wait_for_publish(timeout=8)
        if not info.is_published():
            sys.exit('No se obtuvo confirmacion MQTT (PUBACK).')
        record = {
            'hora_envio_utc': fecha(), 'destino': a.host, 'puerto': a.port,
            'topic': TOPIC, 'payload': message, 'sha256_payload': sha,
            'mqtt_qos': 1, 'mqtt_puback': True,
            'advertencia': 'PUBACK del broker local no confirma recepcion en ThingsBoard ni Pinata.'
        }
        with LOG.open('a', encoding='utf-8') as fp:
            fp.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')
        print('PUBLICACION MQTT ACEPTADA POR EL BROKER LOCAL')
        print('Destino:', a.host, 'puerto', a.port, 'topic', TOPIC)
        print('Temperatura:', a.temperatura, 'Humedad:', a.humedad)
        print('SHA-256 del mensaje:', sha)
        print('Evidencia:', LOG)
        print('Comprueben en ThingsBoard y Pinata si el puente reenvio esta medicion.')
    except (OSError, TimeoutError) as exc:
        sys.exit(f'Error de red: {exc}. Comprobar IP Ethernet, firewall y broker.')
    finally:
        client.disconnect()
        client.loop_stop()

if __name__ == '__main__':
    main()
