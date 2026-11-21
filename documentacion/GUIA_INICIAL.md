# Guía de laboratorio · Fase inicial

**Objetivo:** ejecutar un simulador IoT que publica mensajes MQTT, observar su recepción, exportar evidencias de telemetría y comprobar su integridad.

## Actividad 1. Preparación

- Instalar Python 3.10+, Git y Mosquitto en el equipo correspondiente.
- Clonar el repositorio y crear `configuracion_lab.json` con `preparar_configuracion.ps1`.
- Ejecutar `comprobar_entorno.ps1` y anotar la versión de Python y el adaptador real si se trabaja con cable Ethernet.
- Ejecutar `instalar.ps1` para crear `.venv` e instalar dependencias desde `requirements.txt`.

**Evidencia solicitada:** versiones de herramientas y comprobación de configuración; ocultar credenciales.

## Actividad 2. Broker MQTT

En la computadora del broker:

```powershell
.\generar_config_mosquitto.ps1
.\iniciar_broker.ps1
```

Con la plantilla predeterminada, el listener queda limitado a `127.0.0.1:1883`. Para usar varias máquinas se debe editar primero el JSON local y seleccionar una IP Ethernet real de una red aislada. El script no altera firewall ni detiene servicios.

**Verificación:** en la misma máquina usar `Test-NetConnection 127.0.0.1 -Port 1883` (o la IP Ethernet propia si se utiliza una LAN). Registrar `TcpTestSucceeded: True`.

## Actividad 3. ESP32 virtual

En otra terminal, ejecutar:

```powershell
.\iniciar.ps1
```

En la pestaña **Red y MQTT**, seleccionar broker local e iniciar la conexión. En **Control**, encender el dispositivo y generar tres lecturas. Los campos típicos incluyen secuencia, `boot_id`, temperatura, humedad y tiempo de generación.

**Nota:** es un simulador Python, no un firmware compilado para ESP32.

## Actividad 4. Recepción de mensajes

Antes de generar las siguientes lecturas, iniciar:

```powershell
.\.venv\Scripts\python.exe .\verificar_mqtt.py --mensajes 3 --timeout 90
```

**Verificación:** observar tres mensajes JSON recibidos y una salida normal. La conectividad TCP por sí sola no prueba que un mensaje MQTT haya sido entregado.

## Actividad 5. Evidencias e integridad

En la GUI, elegir **Exportar JSON + CSV + SHA-256**. Verificar los hashes de archivos locales mediante `Get-FileHash` y guardar las evidencias fuera del repositorio público.

**Interpretación:** SHA-256 sirve para detectar modificación de archivos respecto de un valor previamente registrado; no certifica la autenticidad del sensor ni la legitimidad de la telemetría.

## Actividad 6. Integración obligatoria con ThingsBoard

**Requisito:** disponer de conexión a Internet, una cuenta propia de prueba en ThingsBoard y el token de un dispositivo creado para el laboratorio. No se incluye un token real en el repositorio.

1. En ThingsBoard, crear el dispositivo del laboratorio y obtener el token; no registrarlo en capturas, commits ni documentos públicos.
2. Con el broker local encendido, abrir una nueva terminal y ejecutar:

   ```powershell
   .\.venv\Scripts\python.exe .\puente_thingsboard.py
   ```

3. Introducir el token cuando el programa lo solicite (sin guardarlo en el repositorio).
4. Publicar nuevas lecturas desde el ESP32 virtual hacia Mosquitto.
5. Confirmar en ThingsBoard que se reciben mediciones nuevas y documentar secuencia, hora de recepción y captura sin credenciales.

**Criterio de aprobación:** sin evidencia de telemetría nueva en ThingsBoard, esta actividad no está concluida. La verificación local MQTT no la sustituye.

**Nota sobre Pinata:** la integración de ThingsBoard con Pinata/IPFS será obligatoria en la versión completa de la práctica, pero aún no forma parte ejecutable de esta plantilla.

## Cierre

Detener el simulador, el puente y el broker manual de forma ordenada. Completar `documentacion/REGISTRO_EVIDENCIAS.md` en una copia propia del equipo. Para las fases de inyección controlada, análisis de tráfico, preservación y mitigación, consultar `fases/README.md`: **todavía no están implementadas en esta versión base**.
