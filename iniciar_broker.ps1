# Inicia Mosquitto manualmente en el equipo con la IP del broker.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
& (Join-Path $PSScriptRoot 'generar_config_mosquitto.ps1')
$exe = 'C:\Program Files\mosquitto\mosquitto.exe'
if (-not (Test-Path -LiteralPath $exe)) {
    $cmd = Get-Command mosquitto.exe -ErrorAction SilentlyContinue
    if ($cmd) { $exe = $cmd.Source } else { throw 'No se encontro Mosquitto. Instalalo antes.' }
}
$cfg = Get-Content -LiteralPath '.\configuracion_lab.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$escuchas = @(Get-NetTCPConnection -LocalPort ([int]$cfg.broker_port) -State Listen -ErrorAction SilentlyContinue)
if ($escuchas.Count -gt 0) {
    $escuchas | Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table
    throw 'El puerto MQTT ya tiene un listener. Revisa el servicio Mosquitto o el proceso existente; no lo detuve.'
}
Write-Host 'Iniciando Mosquitto... Ctrl+C para detenerlo.' -ForegroundColor Cyan
& $exe -c (Join-Path $PSScriptRoot 'mosquitto_lab.local.conf') -v
