
# ============================================
# DAVID - CAPTURA FORENSE MQTT REAL
# ============================================

param(
    [string]$Caso = "PracticaFinal",
    [int]$MaxMensajes = 0
)

$ErrorActionPreference = "Stop"

$broker = "192.168.50.10"
$puerto = 1883
$topic = "lab/esp32/telemetry"

$mosquitto = "C:\Program Files\mosquitto\mosquitto_sub.exe"

if (!(Test-Path $mosquitto)) {
    throw "No se encontro mosquitto_sub.exe"
}

# Crear una carpeta nueva por cada captura
$fecha = Get-Date -Format "yyyyMMdd_HHmmss_fff"

$carpeta = Join-Path $env:USERPROFILE `
    "Documents\Forense_ESP32_David\Capturas\$Caso\$fecha"

New-Item -ItemType Directory -Path $carpeta -Force |
    Out-Null

$archivo = Join-Path $carpeta "mensajes_mqtt.jsonl"
$registro = Join-Path $carpeta "registro_recepcion.jsonl"

Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "      DAVID - CAPTURA MQTT REAL" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan

Write-Host "Broker: $broker"
Write-Host "Puerto: $puerto"
Write-Host "Topic: $topic"
Write-Host "Carpeta: $carpeta"

Write-Host "`nESCUCHANDO MENSAJES..." -ForegroundColor Yellow

Write-Host ""
Write-Host ("{0,-10} {1,-12} {2,-12} {3,-12} {4}" -f `
    "Secuencia","Temperatura","Humedad","BootID","Estado")

Write-Host ("-" * 75)

# Argumentos del suscriptor MQTT
$argumentos = @(
    "-h", $broker,
    "-p", [string]$puerto,
    "-t", $topic,
    "-F", "%p"
)

if ($MaxMensajes -gt 0) {
    $argumentos += @("-C", [string]$MaxMensajes)
}

# Leer y conservar cada mensaje recibido
& $mosquitto @argumentos | ForEach-Object {

    $linea = [string]$_
    $hora = [DateTime]::UtcNow.ToString("o")

    # Conservar payload recibido
    Add-Content -LiteralPath $archivo `
        -Value $linea -Encoding UTF8

    # Registrar hora local de recepcion en UTC
    $evento = [ordered]@{
        recibido_utc = $hora
        topic = $topic
        payload = $linea
    }

    ($evento | ConvertTo-Json -Compress -Depth 8) |
        Add-Content -LiteralPath $registro -Encoding UTF8

    try {

        $dato = $linea | ConvertFrom-Json

        $estado = "RECIBIDO"

        if (
            [string]$dato.boot_id -eq "JESSI-LAB" -or
            [string]$dato.sequence -eq "9001"
        ) {
            $estado = "SOSPECHOSO"
        }

        Write-Host ("{0,-10} {1,-12} {2,-12} {3,-12} {4}" -f `
            $dato.sequence,
            $dato.temperature_c,
            $dato.humidity_pct,
            $dato.boot_id,
            $estado) -ForegroundColor $(
                if ($estado -eq "SOSPECHOSO") {
                    "Yellow"
                } else {
                    "Green"
                }
            )

    }
    catch {
        Write-Host "Mensaje no JSON conservado." `
            -ForegroundColor Yellow
    }
}

# Generar manifiesto al terminar normalmente
$hashes = foreach ($ruta in @($archivo, $registro)) {

    [PSCustomObject]@{
        Archivo = [IO.Path]::GetFileName($ruta)
        SHA256 = (Get-FileHash $ruta -Algorithm SHA256).Hash
    }
}

$hashes | Export-Csv `
    (Join-Path $carpeta "manifiesto_captura.csv") `
    -NoTypeInformation -Encoding UTF8

Write-Host "`nCAPTURA FINALIZADA" -ForegroundColor Green
Write-Host "Mensajes guardados en: $archivo"

$hashes | Format-Table -AutoSize
