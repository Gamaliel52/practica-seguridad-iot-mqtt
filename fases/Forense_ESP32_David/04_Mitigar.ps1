
# =====================================================
# DAVID - FASE 4: MITIGACION Y VERIFICACION MQTT
# LABORATORIO DE SEGURIDAD IoT
# =====================================================

param(
    [ValidateSet("Simulacion", "Real")]
    [string]$Modo = "Simulacion",

    [string]$Caso = "Ensayo1",

    [string]$Broker = "192.168.50.10",

    [int]$Puerto = 1883
)

$ErrorActionPreference = "Stop"

# -----------------------------------------------------
# 1. CONFIGURAR CARPETAS
# -----------------------------------------------------

$base = Join-Path $env:USERPROFILE "Documents\Forense_ESP32_David\$Modo\$Caso"

$resultados = Join-Path $base "Resultados"

New-Item -ItemType Directory -Path $resultados -Force | Out-Null

$fecha = Get-Date -Format "yyyyMMdd_HHmmss_fff"

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "   DAVID - FASE 4: MITIGACION MQTT" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan

Write-Host "Modo: $Modo"
Write-Host "Caso: $Caso"
Write-Host "Broker: $Broker"
Write-Host "Puerto: $Puerto"

$pruebas = @()

# -----------------------------------------------------
# 2. PRUEBA SIMULADA
# -----------------------------------------------------

if ($Modo -eq "Simulacion") {

    Write-Host "`nINICIANDO SIMULACION..." -ForegroundColor Yellow

    # Politica que se pretende aplicar:
    # solo un dispositivo oficial autenticado puede
    # publicar en el topic de telemetria.

    $clientes = @(
        [PSCustomObject]@{
            Cliente = "ESP32_OFICIAL"
            Autenticado = $true
            Topic = "lab/esp32/telemetry"
        },

        [PSCustomObject]@{
            Cliente = "JESSICA_ANONIMA"
            Autenticado = $false
            Topic = "lab/esp32/telemetry"
        }
    )

    foreach ($cliente in $clientes) {

        $permitido = (
            $cliente.Autenticado -eq $true -and
            $cliente.Cliente -eq "ESP32_OFICIAL"
        )

        $decision = if ($permitido) {
            "PERMITIDO"
        }
        else {
            "RECHAZADO"
        }

        $pruebas += [PSCustomObject]@{
            Cliente = $cliente.Cliente
            TipoPrueba = "POLITICA_SIMULADA"
            Resultado = $decision
            Detalle = "Decision teorica; no se consulto Mosquitto"
        }
    }

    Write-Host "`nPOLITICA DE SEGURIDAD SIMULADA:" -ForegroundColor Green

    $pruebas | Format-Table -AutoSize

    Write-Host "Esta prueba no configura Mosquitto." -ForegroundColor Yellow
}

# -----------------------------------------------------
# 3. PRUEBA REAL DE CONEXION MQTT ANONIMA
# -----------------------------------------------------

if ($Modo -eq "Real") {

    Write-Host "`nPROBANDO CONEXION MQTT SIN CREDENCIALES..." -ForegroundColor Yellow

    $estado = "INCONCLUSO"
    $detalle = "No se obtuvo una respuesta concluyente"

    $tcp = New-Object System.Net.Sockets.TcpClient

    try {

        # Intentar establecer una conexion TCP
        $conexion = $tcp.BeginConnect(
            $Broker,
            $Puerto,
            $null,
            $null
        )

        $conectado = $conexion.AsyncWaitHandle.WaitOne(4000)

        if (-not $conectado) {
            throw "Tiempo de espera agotado al conectar"
        }

        $tcp.EndConnect($conexion)

        Write-Host "Conexion TCP establecida." -ForegroundColor Green

        $tcp.ReceiveTimeout = 4000
        $tcp.SendTimeout = 4000

        $stream = $tcp.GetStream()

        # Construir un paquete MQTT 3.1.1 CONNECT
        # sin usuario ni contrasena.
        # NO publica mensajes.

        $clientId = "DAVID-" + [guid]::NewGuid().ToString("N").Substring(0, 8)

        $idBytes = [Text.Encoding]::UTF8.GetBytes($clientId)

        $remaining = 12 + $idBytes.Length

        [byte[]]$header = @(
            0, 4,
            77, 81, 84, 84,
            4,
            2,
            0, 10,
            0, $idBytes.Length
        )

        [byte[]]$packet = [byte[]]::new(2 + $remaining)

        $packet[0] = 0x10
        $packet[1] = [byte]$remaining

        [Array]::Copy(
            $header, 0,
            $packet, 2,
            $header.Length
        )

        [Array]::Copy(
            $idBytes, 0,
            $packet, 14,
            $idBytes.Length
        )

        # Enviar solicitud de conexion MQTT
        $stream.Write($packet, 0, $packet.Length)

        # Esperar respuesta CONNACK
        [byte[]]$respuesta = [byte[]]::new(4)

        $recibidos = 0

        while ($recibidos -lt 4) {

            $n = $stream.Read(
                $respuesta,
                $recibidos,
                4 - $recibidos
            )

            if ($n -eq 0) {
                break
            }

            $recibidos += $n
        }

        if ($recibidos -eq 4 -and
            $respuesta[0] -eq 0x20 -and
            $respuesta[1] -eq 0x02) {

            $codigo = [int]$respuesta[3]

            switch ($codigo) {

                0 {
                    $estado = "ANONIMO_PERMITIDO"
                    $detalle = "El broker acepto una conexion MQTT sin credenciales"

                    Write-Host "`nALERTA: MQTT ANONIMO PERMITIDO" -ForegroundColor Red
                }

                5 {
                    $estado = "ANONIMO_RECHAZADO"
                    $detalle = "El broker rechazo la conexion MQTT por falta de autorizacion"

                    Write-Host "`nCONEXION ANONIMA RECHAZADA" -ForegroundColor Green
                }

                default {
                    $estado = "MQTT_RECHAZADO_CODIGO_$codigo"
                    $detalle = "El broker rechazo CONNECT con codigo MQTT $codigo"

                    Write-Host "`nMQTT rechazado. Codigo: $codigo" -ForegroundColor Yellow
                }
            }
        }
        else {

            $estado = "SIN_CONNACK_VALIDO"
            $detalle = "No se recibio una respuesta MQTT CONNACK completa y valida"

            Write-Host "No se obtuvo una respuesta MQTT valida." -ForegroundColor Yellow
        }
    }
    catch {

        $estado = "ERROR_O_BLOQUEO_RED"
        $detalle = $_.Exception.Message

        Write-Host "`nNo fue posible completar la prueba." -ForegroundColor Yellow
        Write-Host $detalle
    }
    finally {

        $tcp.Close()
    }

    $pruebas += [PSCustomObject]@{
        Cliente = "DAVID_SIN_CREDENCIALES"
        TipoPrueba = "MQTT_CONNECT_REAL"
        Resultado = $estado
        Detalle = $detalle
    }

    $pruebas | Format-Table -AutoSize
}

# -----------------------------------------------------
# 4. GUARDAR RESULTADOS
# -----------------------------------------------------

$rutaCSV = Join-Path $resultados "mitigacion_$fecha.csv"

$pruebas |
    Export-Csv -LiteralPath $rutaCSV `
    -NoTypeInformation -Encoding UTF8

# -----------------------------------------------------
# 5. GENERAR INFORME
# -----------------------------------------------------

$rutaInforme = Join-Path $resultados "informe_mitigacion_$fecha.txt"

$informe = @"
=========================================
INFORME DE MITIGACION MQTT
=========================================

Responsable: David
Fecha: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")

Modo: $Modo
Caso: $Caso

Broker: $Broker
Puerto: $Puerto

OBJETIVO:

Evaluar si un cliente sin credenciales
puede conectarse al broker MQTT del
laboratorio IoT.

CONTROLES RECOMENDADOS:

1. Deshabilitar el acceso anonimo.
2. Configurar usuarios y contrasenas.
3. Implementar permisos ACL por topic.
4. Restringir conexiones mediante firewall.
5. Validar la identidad del dispositivo.
6. Registrar intentos de acceso sospechosos.

RESULTADOS:

$($pruebas | Out-String)

OBSERVACIONES:

En simulacion se evalua una politica
teorica de acceso.

En modo real se comprueba MQTT CONNECT
sin credenciales, pero no se publica
telemetria ni se verifican las ACL.

Una conexion rechazada por firewall o
un error de red no demuestra por si solo
que Mosquitto tenga autenticacion activa.

La mitigacion real debera ser aplicada
por el administrador del broker.

=========================================
FIN DEL INFORME
=========================================
"@

$informe |
    Set-Content -LiteralPath $rutaInforme -Encoding UTF8

# -----------------------------------------------------
# 6. FINALIZAR
# -----------------------------------------------------

Write-Host ""
Write-Host "=========================================" -ForegroundColor Green
Write-Host "FASE 4 FINALIZADA" -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Green

Write-Host "Resultados guardados en:"
Write-Host $resultados

Write-Host "`nArchivos:"
Write-Host $rutaCSV
Write-Host $rutaInforme
