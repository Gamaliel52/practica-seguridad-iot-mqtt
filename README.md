# Laboratorio guiado: ESP32 virtual, MQTT y análisis de seguridad IoT

Repositorio **plantilla** para una práctica colaborativa de seguridad IoT. Incluye un simulador de comportamiento ESP32 escrito en Python (no emula el microcontrolador físico), Mosquitto, un observador MQTT y un puente **obligatorio** a ThingsBoard para completar la fase de integración. Los módulos de inyección controlada, Wireshark y análisis forense serán integrados después de revisar sus scripts originales.

> **Estado: versión base para revisión y reproducción local.** La sintaxis Python y las pruebas unitarias fueron verificadas sin iniciar una red real. La ejecución completa en Windows con Mosquitto, interfaz gráfica y ThingsBoard requiere validación por el instructor antes de distribuirse como práctica definitiva.

## Inicio rápido: una sola computadora (Windows)

**Requisitos:** Python 3.10 o posterior, Windows PowerShell 5.1 o PowerShell 7, Mosquitto instalado. Internet es necesario para instalar paquetes y para completar la integración obligatoria con ThingsBoard.

1. Descarga el repositorio con `git clone URL_DEL_REPOSITORIO` o usa **Use this template** para crear tu copia. Abre PowerShell dentro de la carpeta descargada.
2. Crea una configuración **propia** a partir de la plantilla:

   ```powershell
   .\preparar_configuracion.ps1
   notepad .\configuracion_lab.json
   ```

3. La plantilla viene preparada para una demostración **local** con `127.0.0.1`. No requiere configurar IP estática ni publicar el puerto en la red. Instala dependencias:

   ```powershell
   .\instalar.ps1
   .\comprobar_entorno.ps1
   ```

4. En una primera terminal inicia el broker. Si el puerto 1883 ya está ocupado por un servicio Mosquitto, el script **avisa y no detiene ningún servicio**:

   ```powershell
   .\iniciar_broker.ps1
   ```

5. En una segunda terminal abre el ESP32 virtual:

   ```powershell
   .\iniciar.ps1
   ```

   En la GUI selecciona **Broker local**, pulsa **Conectar MQTT**, luego **Encender** y genera telemetría.

6. En una tercera terminal observa tres publicaciones:

   ```powershell
   .\.venv\Scripts\python.exe .\verificar_mqtt.py --mensajes 3 --timeout 90
   ```

7. Para exportar registros y hashes, utiliza la pestaña **Evidencias** del simulador. Los archivos generados permanecen **fuera del control de versiones**.

## Práctica con varias estaciones y switch aislado

Cada equipo clona el mismo repositorio pero crea su **propio** `configuracion_lab.json`, que Git ignora. En la estación que ejecuta Mosquitto, cambia `broker_host` por **su IP real de Ethernet** y `ethernet_adapter` por el nombre exacto del adaptador físico (`Get-NetAdapter`). Ejecuta `generar_config_mosquitto.ps1` y después `iniciar_broker.ps1`. En las demás estaciones, usa esa misma IP del broker, pero el adaptador configurado será el de **cada equipo**, no el del profesor.

Ejemplo **ficticio**: una red aislada podría usar `192.168.77.10` como broker; **no es una dirección asignada automáticamente**. Nunca copies una dirección de ejemplo sin verificar tu propia red.

No conectes un broker con `allow_anonymous true` a Internet ni a Wi-Fi público. Esta configuración insegura solo sirve para un laboratorio cerrado, bajo supervisión.

## Integración obligatoria con ThingsBoard

Después de validar las lecturas en el broker local, **es obligatorio ejecutar y verificar el puente `puente_thingsboard.py`** para completar esta fase de la práctica. Antes, el equipo debe crear un dispositivo de laboratorio en ThingsBoard y obtener su token. El puente solicita ese token al iniciarse; **no está incluido** y no debe publicarse, fotografiarse ni guardarse en el repositorio:

```powershell
.\.venv\Scripts\python.exe .\puente_thingsboard.py
```

Se necesita Internet y una cuenta de prueba. **Criterio de finalización:** verificar en ThingsBoard que aparezca telemetría nueva procedente del simulador, registrar una captura sin exponer el token y documentar al menos una secuencia y su marca temporal. La prueba local de MQTT es una **etapa previa**, no sustituye esta integración.

**Alcance de esta versión:** el puente a ThingsBoard sí está incluido, pero **la integración ThingsBoard → Pinata/IPFS todavía no está implementada en este paquete**. Pinata formará parte obligatoria de la práctica completa una vez que se incorpore y valide la configuración de Rule Chain correspondiente; no se debe afirmar que ya funciona.

## Archivos principales

| Archivo | Uso |
|---|---|
| `app.py`, `sim_core.py` | Simulador gráfico y motor de telemetría |
| `lab_config.py`, `configuracion_lab.example.json` | Configuración portable de ejemplo |
| `preparar_configuracion.ps1` | Crea `configuracion_lab.json` local, sin sobrescribirlo |
| `instalar.ps1`, `iniciar.ps1` | Instalación e inicio del simulador |
| `iniciar_broker.ps1`, `generar_config_mosquitto.ps1` | Arranque y configuración local de Mosquitto |
| `verificar_mqtt.py` | Suscriptor de prueba de solo lectura |
| `puente_thingsboard.py` | Reenvío MQTT/TLS a ThingsBoard (fase obligatoria) |
| `documentacion/` | Instrucciones, límites, criterios y checklist |
| `fases/` | Plan de integración de las fases restantes |

## Repositorio plantilla y entregas

1. El profesor publica esta base como repositorio **privado** hasta terminar la validación y la revisión de autoría.
2. En **Settings**, habilita **Template repository**.
3. Cada equipo pulsa **Use this template** para crear su propia copia, o clona el proyecto original si solo necesita trabajar localmente.
4. Los equipos cambian únicamente su configuración local y completan las actividades y evidencias indicadas en el manual.
5. Antes de publicar, revisa [`documentacion/REVISION_PREPUBLICACION.md`](documentacion/REVISION_PREPUBLICACION.md).

## Alcance y autoría

Esta versión no incluye datos personales, tokens, archivos `.pcapng`, registros reales ni rutas de estaciones de trabajo. No incorpora todavía el código original de los demás participantes. La autoría/licencia para distribución pública debe aprobarse por los autores; véase [`AVISO_DE_AUTORIA.md`](AVISO_DE_AUTORIA.md).
