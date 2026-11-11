param([switch]$RegistrarAntes)
$ErrorActionPreference = 'Stop'
function Invoke-DockerChecked([string[]]$Arguments) {
    # Nativos escrevem progresso no stderr; a validade vem do exit code.
    $ErrorActionPreference = 'Continue'
    & docker @Arguments
    if ($LASTEXITCODE -ne 0) { throw ('Docker falhou: ' + ($Arguments -join ' ')) }
}
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location -LiteralPath $root
$evidence = Join-Path $root 'Fase7/evidencias/integracao'
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$beforePath = Join-Path $evidence 'reinicio-antes.json'
$currentBoot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime()
$bootEpoch = ([DateTimeOffset]$currentBoot).ToUnixTimeSeconds()
if ($RegistrarAntes) {
    @{ boot_utc = $currentBoot.ToString('o'); boot_epoch = $bootEpoch; registrado_epoch = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() } |
        ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath $beforePath
    Write-Host 'Boot registrado. Salve seus trabalhos e reinicie o Windows; depois execute este script sem -RegistrarAntes.'
    exit 0
}
if (-not (Test-Path -LiteralPath $beforePath)) { throw 'Registre o boot antes de reiniciar usando -RegistrarAntes.' }
$before = Get-Content -Raw -Encoding UTF8 -LiteralPath $beforePath | ConvertFrom-Json
if (-not $before.boot_epoch -or $bootEpoch -le [long]$before.boot_epoch -or $bootEpoch -le [long]$before.registrado_epoch) {
    throw 'O Windows ainda nao reiniciou desde o registro. Validacao recusada.'
}
Invoke-DockerChecked @('info', '--format', '{{.ServerVersion}}')
$started = [DateTime]::UtcNow
Invoke-DockerChecked @('compose', 'up', '-d', '--build')
Invoke-DockerChecked @('compose', 'wait', 'testes')
$result = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidence 'resultado-atual.json') | ConvertFrom-Json
$runDate = [DateTime]::ParseExact($result.execucao_utc, "yyyyMMdd'T'HHmmss'Z'", [Globalization.CultureInfo]::InvariantCulture)
if ($result.resultado -ne 'PASSOU' -or $runDate -lt $started.AddSeconds(-2)) {
    throw 'Resultado nao aprovado ou antigo. Execute docker compose run --rm testes e tente novamente.'
}
$proof = @{ resultado = 'PASSOU'; boot_anterior_utc = $before.boot_utc; boot_atual_utc = $currentBoot.ToString('o'); execucao_utc = $result.execucao_utc }
$proof | ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $evidence 'reinicio-validado.json')
& (Join-Path $PSScriptRoot 'registrar-evidencia-reinicio.ps1')
Write-Host 'Reinicio real do Windows e testes posteriores comprovados em reinicio-validado.json.'
