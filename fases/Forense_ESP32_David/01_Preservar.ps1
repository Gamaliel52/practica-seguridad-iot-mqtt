
param(
    [ValidateSet("Simulacion","Real")]
    [string]$Modo = "Simulacion",
    [string]$Caso = "Ensayo1",
    [string]$RutaAtaque = ""
)

$ErrorActionPreference = "Stop"

$base = Join-Path $env:USERPROFILE "Documents\Forense_ESP32_David\$Modo\$Caso"
$evidencias = Join-Path $base "Evidencias"

New-Item -ItemType Directory -Path $evidencias -Force | Out-Null

$original = Join-Path $evidencias "01_original.json"
$ataque = Join-Path $evidencias "02_ataque.json"

$cid = "bafkreifwj2lqbsnbfq5u6a7r5uijqbaccoekn74jko7xvi2sj6nyvsavpy"
$hashOriginal = "B64E9700C9A12C3B4F03F1ED109804021388A6FF8953BF7AA3524F9B8AC8157E"

if ((Test-Path $original) -or (Test-Path $ataque)) {
    throw "Ya hay evidencias en este caso. Utiliza otro nombre de caso."
}

if ($Modo -eq "Simulacion") {

    $datosOriginales = @{
        device_id = "ESP32-VIRTUAL-01"
        origen = "SIMULACION"
        telemetry = @{
            temperature_c = 4.5
            humidity_pct = 65.56
            sequence = 4
            boot_id = "22149887"
            status = "ONLINE"
        }
    }

    $datosAtaque = @{
        device_id = "ESP32-VIRTUAL-01"
        origen = "SIMULACION"
        telemetry = @{
            temperature_c = 45.0
            humidity_pct = 10.0
            sequence = 9001
            boot_id = "JESSI-LAB"
            status = "ONLINE"
        }
    }

    $datosOriginales | ConvertTo-Json -Depth 10 |
        Set-Content $original -Encoding UTF8

    $datosAtaque | ConvertTo-Json -Depth 10 |
        Set-Content $ataque -Encoding UTF8
}
else {

    if (!(Test-Path $RutaAtaque -PathType Leaf)) {
        throw "No se encontro el archivo de ataque indicado."
    }

    $respaldo = Join-Path $env:USERPROFILE "Documents\Forense_ESP32_David\ESP32_original_lectura4.json"

    if (Test-Path $respaldo) {
        Copy-Item $respaldo $original
    }
    else {
        $url = "https://gateway.pinata.cloud/ipfs/$cid"
        Invoke-WebRequest -Uri $url -OutFile $original
    }

    $hash = (Get-FileHash $original -Algorithm SHA256).Hash

    if ($hash -ne $hashOriginal) {
        throw "ALERTA: El respaldo original no coincide con el hash esperado."
    }

    # Conservar el archivo recibido sin modificar
    $extension = [IO.Path]::GetExtension($RutaAtaque)
    $copia = Join-Path $evidencias "03_fuente_ataque$extension"
    Copy-Item $RutaAtaque $copia

    # Leer JSON o JSONL
    $contenido = Get-Content $copia -Raw
    $registros = @()

    try {
        $registros = @(ConvertFrom-Json -InputObject $contenido -ErrorAction Stop)
    }
    catch {
        foreach ($linea in (Get-Content $copia)) {
            if ([string]::IsNullOrWhiteSpace($linea)) { continue }
            try {
                $registros += ConvertFrom-Json -InputObject $linea -ErrorAction Stop
            }
            catch { }
        }
    }

    $sospechoso = $null

    foreach ($registro in $registros) {

        $candidatos = @(
            $registro,
            $registro.payload,
            $registro.telemetry,
            $registro.msg,
            $registro.data,
            $registro.message
        )

        foreach ($candidato in $candidatos) {

            if ($null -eq $candidato) { continue }

            if ($candidato -is [string]) {
                try {
                    $candidato = ConvertFrom-Json -InputObject $candidato
                }
                catch { continue }
            }

            $valores = @($candidato, $candidato.telemetry, $candidato.payload)

            foreach ($v in $valores) {
                if ($null -eq $v) { continue }

                $identificado = (
                    [string]$v.sequence -eq "9001" -or
                    [string]$v.boot_id -eq "JESSI-LAB"
                )

                if ($identificado -and
                    $null -ne $v.temperature_c -and
                    $null -ne $v.humidity_pct) {
                    $sospechoso = $v
                }
            }
        }
    }

    if ($null -eq $sospechoso) {
        throw "No se encontro el ataque. Revisa el formato del archivo recibido."
    }

    $datosAtaque = @{
        device_id = "ESP32-VIRTUAL-01"
        origen = "ARCHIVO_DE_EVIDENCIA"
        archivo_fuente = [IO.Path]::GetFileName($RutaAtaque)
        telemetry = @{
            temperature_c = $sospechoso.temperature_c
            humidity_pct = $sospechoso.humidity_pct
            sequence = $sospechoso.sequence
            boot_id = $sospechoso.boot_id
        }
    }

    $datosAtaque | ConvertTo-Json -Depth 10 |
        Set-Content $ataque -Encoding UTF8
}

$manifest = @(
    [PSCustomObject]@{
        Archivo = "01_original.json"
        SHA256 = (Get-FileHash $original -Algorithm SHA256).Hash
    },
    [PSCustomObject]@{
        Archivo = "02_ataque.json"
        SHA256 = (Get-FileHash $ataque -Algorithm SHA256).Hash
    }
)

$manifest | Export-Csv `
    (Join-Path $evidencias "manifiesto.csv") `
    -NoTypeInformation -Encoding UTF8

Write-Host "`nFASE 1 COMPLETADA" -ForegroundColor Green
Write-Host "Modo: $Modo"
Write-Host "Carpeta: $evidencias"

$manifest | Format-Table -AutoSize
