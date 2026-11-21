# Copia la plantilla solo si el alumno no tiene configuración propia.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (Test-Path -LiteralPath '.\configuracion_lab.json') {
    Write-Host 'La configuracion local ya existe; NO se sobrescribio.' -ForegroundColor Yellow
} else {
    Copy-Item -LiteralPath '.\configuracion_lab.example.json' -Destination '.\configuracion_lab.json'
    Write-Host 'Configuracion creada. EDITA IP y nombre del adaptador antes de iniciar.' -ForegroundColor Green
}
