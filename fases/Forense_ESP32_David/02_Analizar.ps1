
# ============================================
# DAVID - FASE 2: ANALISIS FORENSE
# ============================================

param(
    [ValidateSet("Simulacion", "Real")]
    [string]$Modo = "Simulacion",

    [string]$Caso = "Ensayo1"
)

$ErrorActionPreference = "Stop"

# 1. Rutas del laboratorio

$base = Join-Path $env:USERPROFILE "Documents\Forense_ESP32_David\$Modo\$Caso"

$evidencias = Join-Path $base "Evidencias"
$resultados = Join-Path $base "Resultados"

$archivoOriginal = Join-Path $evidencias "01_original.json"
$archivoAtaque = Join-Path $evidencias "02_ataque.json"
$archivoManifiesto = Join-Path $evidencias "manifiesto.csv"

# 2. Comprobar que existen las evidencias

foreach ($ruta in @(
    $archivoOriginal,
    $archivoAtaque,
    $archivoManifiesto
)) {
    if (!(Test-Path -LiteralPath $ruta -PathType Leaf)) {
        throw "Falta el archivo: $ruta. Ejecuta primero la fase 1."
    }
}

New-Item -ItemType Directory -Path $resultados -Force |
    Out-Null

Write-Host ""
Write-Host "===================================="
Write-Host "   DAVID - ANALISIS FORENSE"
Write-Host "===================================="
Write-Host "Modo: $Modo"
Write-Host "Caso: $Caso"

# 3. Verificar integridad con SHA-256

Write-Host "`n[1] VERIFICANDO EVIDENCIAS..." -ForegroundColor Cyan

$manifiesto = Import-Csv -LiteralPath $archivoManifiesto -Encoding UTF8

foreach ($registro in $manifiesto) {

    $ruta = Join-Path $evidencias $registro.Archivo

    if (!(Test-Path -LiteralPath $ruta -PathType Leaf)) {
        throw "No se encuentra: $($registro.Archivo)"
    }

    $hashActual = (
        Get-FileHash -LiteralPath $ruta -Algorithm SHA256
    ).Hash

    if ($hashActual -ne $registro.SHA256) {
        throw "ALERTA: Integridad alterada en $($registro.Archivo)"
    }

    Write-Host "VERIFICADO: $($registro.Archivo)" -ForegroundColor Green
}

# 4. Leer los archivos JSON

Write-Host "`n[2] EXTRAYENDO DATOS..." -ForegroundColor Cyan

$original = Get-Content -LiteralPath $archivoOriginal -Raw -Encoding UTF8 |
    ConvertFrom-Json

$ataque = Get-Content -LiteralPath $archivoAtaque -Raw -Encoding UTF8 |
    ConvertFrom-Json

if ($null -eq $original.telemetry -or
    $null -eq $ataque.telemetry) {
    throw "Los archivos no contienen el objeto telemetry."
}

# 5. Comparar los valores

Write-Host "`n[3] COMPARANDO LECTURAS..." -ForegroundColor Cyan

$campos = @(
    "temperature_c",
    "humidity_pct",
    "sequence",
    "boot_id"
)

$comparacion = foreach ($campo in $campos) {

    $antes = [string]$original.telemetry.$campo
    $despues = [string]$ataque.telemetry.$campo

    [PSCustomObject]@{
        Campo = $campo
        Original = $antes
        Sospechoso = $despues
        Resultado = if ($antes -eq $despues) {
            "COINCIDE"
        }
        else {
            "DIFERENTE"
        }
    }
}

$comparacion | Format-Table -AutoSize

# 6. Identificar la lectura del ataque de laboratorio

$bootSospechoso = [string]$ataque.telemetry.boot_id
$secuenciaSospechosa = [string]$ataque.telemetry.sequence

$indicadorAtaque = (
    $bootSospechoso -eq "JESSI-LAB" -or
    $secuenciaSospechosa -eq "9001"
)

if ($indicadorAtaque) {
    $diagnostico = "Lectura identificada con los marcadores del ataque MQTT de laboratorio."
    Write-Host "`nLECTURA SOSPECHOSA IDENTIFICADA" -ForegroundColor Yellow
}
else {
    $diagnostico = "No se encontraron los marcadores conocidos del ataque."
    Write-Host "`nNo se encontraron marcadores conocidos." -ForegroundColor Yellow
}

# 7. Guardar la comparacion

$csv = Join-Path $resultados "comparacion.csv"

$comparacion |
    Export-Csv -LiteralPath $csv -NoTypeInformation -Encoding UTF8

# 8. Crear informe forense

$fecha = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")

$informe = @"
============================================
INFORME FORENSE - DAVID
============================================

Fecha del analisis: $fecha
Modo: $Modo
Caso: $Caso

DISPOSITIVO:
$($original.device_id)

INTEGRIDAD:
Los archivos coinciden con sus hashes
registrados en el manifiesto.

DATOS ORIGINALES:
Temperatura: $($original.telemetry.temperature_c)
Humedad: $($original.telemetry.humidity_pct)
Secuencia: $($original.telemetry.sequence)
Boot ID: $($original.telemetry.boot_id)

DATOS SOSPECHOSOS:
Temperatura: $($ataque.telemetry.temperature_c)
Humedad: $($ataque.telemetry.humidity_pct)
Secuencia: $($ataque.telemetry.sequence)
Boot ID: $($ataque.telemetry.boot_id)

DIAGNOSTICO:
$diagnostico

LIMITACIONES:
Las lecturas corresponden a instantes distintos.

Las diferencias de temperatura y humedad
no demuestran por si solas una manipulacion.

Es necesario corroborar el origen del
mensaje con registros MQTT y con la
captura de Wireshark de Sandra.

Este analisis no modifica ThingsBoard,
Pinata ni las evidencias originales.

============================================
FIN DEL INFORME
============================================
"@

$rutaInforme = Join-Path $resultados "informe_analisis.txt"

$informe | Set-Content -LiteralPath $rutaInforme -Encoding UTF8

# 9. Resultado

Write-Host ""
Write-Host "===================================="
Write-Host "FASE 2 COMPLETADA" -ForegroundColor Green
Write-Host "===================================="

Write-Host "Comparacion: $csv"
Write-Host "Informe: $rutaInforme"
