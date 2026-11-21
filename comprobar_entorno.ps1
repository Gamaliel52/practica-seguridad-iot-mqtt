# Diagnostico de solo lectura; NO altera red, firewall ni servicios.
$ErrorActionPreference = 'Continue'
Set-Location -LiteralPath $PSScriptRoot
Write-Host "`n=== ENTORNO PYTHON ===" -ForegroundColor Cyan
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 --version }
elseif (Get-Command python -ErrorAction SilentlyContinue) { python --version }
else { Write-Warning 'Python no encontrado' }
Write-Host "`n=== ADAPTADORES DE RED ===" -ForegroundColor Cyan
Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' } |
    Select-Object InterfaceAlias, IPAddress, PrefixLength, AddressState |
    Format-Table -AutoSize
Write-Host "`n=== CONFIGURACION LAB ===" -ForegroundColor Cyan
$path = Join-Path $PSScriptRoot 'configuracion_lab.json'
if (Test-Path $path) {
    $c = Get-Content $path -Raw | ConvertFrom-Json
    [pscustomobject]@{ Broker=$c.broker_host; Puerto=$c.broker_port; Interfaz=$c.ethernet_adapter; Topic=$c.mqtt_topic } | Format-List
} else { Write-Warning 'Falta configuracion_lab.json: ejecuta preparar_configuracion.ps1' }
Write-Host "`n=== MOSQUITTO ===" -ForegroundColor Cyan
Get-Service mosquitto -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType
$puerto = if (Test-Path $path) { [int]$c.broker_port } else { 1883 }
Get-NetTCPConnection -LocalPort $puerto -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table
Write-Host 'Diagnostico finalizado: no se modificaron ajustes.' -ForegroundColor Green
