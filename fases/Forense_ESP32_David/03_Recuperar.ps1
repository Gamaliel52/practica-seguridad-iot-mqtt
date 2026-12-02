
param(
    [ValidateSet("Simulacion","Real")]
    [string]$Modo = "Simulacion",
    [string]$Caso = "Ensayo1"
)

$ErrorActionPreference = "Stop"

$base = Join-Path $env:USERPROFILE "Documents\Forense_ESP32_David\$Modo\$Caso"
$evidencias = Join-Path $base "Evidencias"
$resultados = Join-Path $base "Resultados"

New-Item -ItemType Directory -Path $resultados -Force | Out-Null

$archivoOriginal = Join-Path $evidencias "01_original.json"
$manifiesto = Join-Path $evidencias "manifiesto.csv"

if (!(Test-Path $archivoOriginal)) {
    throw "No existe el respaldo original. Ejecuta primero la fase 1."
}

if (!(Test-Path (Join-Path $resultados "comparacion.csv"))) {
    throw "Ejecuta primero la fase 2 de analisis."
}

# Comprobar integridad del respaldo
$registro = Import-Csv $manifiesto |
    Where-Object { $_.Archivo -eq "01_original.json" }

if (!$registro) {
    throw "El respaldo no aparece en el manifiesto."
}

$hashActual = (Get-FileHash $archivoOriginal -Algorithm SHA256).Hash

if ($hashActual -ne $registro.SHA256) {
    throw "ALERTA: Fallo la verificacion de integridad."
}

Write-Host "RESPALDO ORIGINAL VERIFICADO" -ForegroundColor Green

# Leer los datos originales
$datos = Get-Content $archivoOriginal -Raw | ConvertFrom-Json

$cid = if ($Modo -eq "Real") {
    "bafkreifwj2lqbsnbfq5u6a7r5uijqbaccoekn74jko7xvi2sj6nyvsavpy"
}
else {
    "SIMULACION_SIN_CID_REAL"
}

# Preparar recuperacion
$recuperacion = [ordered]@{
    device_id = $datos.device_id
    temperature_c = [double]$datos.telemetry.temperature_c
    humidity_pct = [double]$datos.telemetry.humidity_pct
    status = "RECOVERY_PROPOSED"
    recovery_cid = $cid
    recovery_original_sequence = $datos.telemetry.sequence
    recovery_original_boot_id = $datos.telemetry.boot_id
    recovery_time_utc = (Get-Date).ToUniversalTime().ToString("o")
    recovery_mode = $Modo
    observacion = "Valores historicos recuperados; no representan necesariamente el estado actual."
}

$salida = Join-Path $resultados "recuperacion_preparada.json"

if (Test-Path $salida) {
    throw "La recuperacion ya existe. Utiliza otro caso."
}

$recuperacion | ConvertTo-Json -Depth 10 |
    Set-Content $salida -Encoding UTF8

# Solo durante la simulacion
if ($Modo -eq "Simulacion") {

    $estado = Join-Path $resultados "estado_simulado_recuperado.json"

    $recuperacion | ConvertTo-Json -Depth 10 |
        Set-Content $estado -Encoding UTF8

    Write-Host "ESTADO SIMULADO RECUPERADO" -ForegroundColor Green
}

Write-Host "`nFASE 3 COMPLETADA" -ForegroundColor Green
Write-Host "Archivo: $salida"

$recuperacion | Format-List
