# Aporte de Jessica: inyección de telemetría MQTT

## Objetivo

Este directorio reúne una variante del script de prueba aportado por Jessica para el laboratorio de seguridad IoT. Su propósito es comprobar, **exclusivamente en una red de laboratorio autorizada**, si un broker MQTT que admite clientes sin credenciales acepta un mensaje que aparenta proceder del ESP32 virtual.

El script publica una sola lectura de prueba en `lab/esp32/telemetry`, destinada al broker privado configurado para el laboratorio. **No modifica los archivos de Gamaliel ni configura el broker, el firewall o ThingsBoard.**

## Archivo incluido

- `jessica_inyeccion.py`: versión aportada en el ZIP recibido; prepara el JSON, calcula su SHA-256, publica con MQTT QoS 1 y registra un resultado local si se confirma la publicación.

### Parámetros utilizados en la prueba

| Campo | Valor predeterminado |
|---|---|
| Broker MQTT | `192.168.50.10` |
| Puerto | `1883` |
| Tema | `lab/esp32/telemetry` |
| Identificador declarado | `ESP32-VIRTUAL-01` |
| Temperatura | `45.0 °C` |
| Humedad | `10.0 %` |
| Secuencia | `9001` |
| Identificador de arranque | `JESSI-LAB` |
| Indicador del ensayo | `INYECCION_AUTORIZADA_JESSICA` |

## Requisitos

- Red Ethernet de pruebas autorizada y broker MQTT local operativo.
- Python 3 y la biblioteca `paho-mqtt` versión 2.x.
- Permisos de acceso al broker para esta prueba, establecidos por la persona responsable del laboratorio.

En Debian/WSL, dentro de esta carpeta:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## Ejecución de la variante incluida

```bash
python3 jessica_inyeccion.py --host 192.168.50.10
```

Se genera un mensaje con los valores de prueba y se publica una vez. Si se recibe una confirmación MQTT (`PUBACK`), se escribe el registro local `evidencia_jessica.jsonl`, con fecha de envío, contenido del mensaje y hash SHA-256 calculado sobre los bytes del JSON publicado.

**Interpretación del resultado:** `PUBACK` demuestra la aceptación del mensaje por el broker MQTT; por sí solo no confirma la recepción en ThingsBoard, el almacenamiento en Pinata ni la validez física de la medición. Es necesario contrastar esas fases con sus respectivos registros.

## Alcance de esta entrega

Este directorio se ha creado para agregar el aporte de Jessica **sin sustituir ni editar archivos existentes** del repositorio principal. No incluye configuraciones del broker, reglas del firewall, tokens, contraseñas ni evidencias reales generadas durante la práctica.

**Trazabilidad:** las capturas del ensayo registran la ejecución de `ataque.py --real`; el ZIP entregado para esta contribución contenía `jessica_inyeccion.py`. Se conserva el nombre y el contenido del archivo efectivamente recibido, sin atribuirle de manera automática los resultados de `ataque.py`. Cuando la autora entregue el archivo exacto usado en la demostración, podrá incorporarse en una revisión separada para que el código coincida con las figuras del informe.

## Consideraciones para la documentación forense

En la demostración se emplearon valores anómalos de temperatura y humedad y una secuencia identificable. La comparación con telemetría legítima se realiza mediante los campos `sequence`, `boot_id`, `temperature_c` y `humidity_pct`; los registros de captura y las marcas de tiempo permiten distinguir la medición de prueba de la transmisión normal.

El hash SHA-256 es una referencia de integridad de un contenido concreto. No constituye, por sí solo, prueba de autenticidad del emisor ni sustituye la preservación de los archivos originales y la cadena de custodia.

## Referencias de los componentes

- Eclipse Paho MQTT: https://eclipse.dev/paho/
- Especificación MQTT: https://mqtt.org/
- ThingsBoard Cloud: https://thingsboard.cloud/

