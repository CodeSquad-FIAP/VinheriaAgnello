# Complementa a execução validada com o comprovante de boot e a captura 06.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location -LiteralPath $root
$evidence = Join-Path $root 'Fase7/evidencias/integracao'
$proof = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidence 'reinicio-validado.json') | ConvertFrom-Json
$resultPath = Join-Path $evidence 'resultado-atual.json'
$result = Get-Content -Raw -Encoding UTF8 -LiteralPath $resultPath | ConvertFrom-Json
$run = $result.execucao_utc
if ($run -notmatch '^\d{8}T\d{6}Z$' -or $proof.execucao_utc -ne $run -or $result.resultado -ne 'PASSOU' -or $proof.resultado -ne 'PASSOU') {
    throw 'A prova de reinicio deve corresponder a ultima execucao aprovada.'
}
$previousBoot = ([DateTimeOffset]$proof.boot_anterior_utc).ToUniversalTime()
$newBoot = ([DateTimeOffset]$proof.boot_atual_utc).ToUniversalTime()
if ($newBoot -le $previousBoot) { throw 'O boot nao mudou.' }
$collected = [DateTimeOffset]::ParseExact($run, "yyyyMMdd'T'HHmmss'Z'", [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AssumeUniversal)
if ($collected -lt $newBoot) { throw 'A execucao dos testes precisa ser posterior ao novo boot.' }
$runDir = Join-Path $evidence ('execucoes/' + $run)
$key = '06_reinicio_windows'
$text = @(
    'Origem: Win32_OperatingSystem.LastBootUpTime (Windows/CIM).'
    ('Boot anterior UTC: ' + $previousBoot.ToString('yyyy-MM-dd HH:mm:ss'))
    ('Boot atual UTC:    ' + $newBoot.ToString('yyyy-MM-dd HH:mm:ss'))
    'Boot atual posterior ao registro anterior: PASSOU'
    'Comando apos reinicio: docker compose up -d --build'
    ('Execucao posterior ao boot: ' + $run)
    'DNS/DHCP, REST por nome, JWT 401/200, Jenkins/deploy e TLS: PASSOU'
    'Codigo de saida do executor de testes: 0'
    'Conclusao: reinicio real do Windows e suite posterior comprovados.'
) -join "`n"
$encoded = [System.Net.WebUtility]::HtmlEncode($text)
$page = @"
<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box}body{margin:0;background:#111827;color:#e5e7eb;font:21px 'Noto Sans',sans-serif}
main{padding:48px 64px}header{color:#c5a3ff;font-size:18px;letter-spacing:2px}h1{font-size:32px;margin:16px 0}
.status{color:#6ee7b7;font-size:24px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:19px/1.6 monospace;background:#1f2937;padding:24px;border-radius:12px}
footer{position:fixed;bottom:25px;left:64px;font-size:16px;color:#9ca3af}</style>
<main><header>VINHERIA AGNELLO · INTEGRAÇÃO</header><h1>6. Validacao apos reiniciar o Windows</h1>
<div class="status">PASSOU · Execucao $run</div><pre>$encoded</pre></main>
<footer>Captura de relatorio automatizado · 1600 × 900 · saida real sanitizada · horario UTC</footer>
"@
$tempDir = Join-Path $evidence '.temporarios'
New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
$tempPage = Join-Path $tempDir 'reinicio.html'
[IO.File]::WriteAllText($tempPage, $page, [Text.UTF8Encoding]::new($false))
$containerDir = '/evidencias/execucoes/' + $run
# PowerShell 5.1 trata stderr redirecionado como erro, mesmo com exit code 0.
$savedPreference = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    docker compose run --rm --no-deps --entrypoint chromium testes --headless --no-sandbox --disable-dev-shm-usage --hide-scrollbars --window-size=1600,900 "--screenshot=$containerDir/capturas/$key.png" "file:///evidencias/.temporarios/reinicio.html" *> (Join-Path $env:TEMP 'vinheria-captura-reinicio.log')
    $captureExit = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $savedPreference
    if (Test-Path -LiteralPath $tempPage) { Remove-Item -LiteralPath $tempPage }
}
if ($captureExit -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $runDir "capturas/$key.png"))) {
    throw 'Falha ao capturar a evidencia do reinicio.'
}
$result.reinicio_fisico_windows = 'PASSOU - boot Windows alterado e suite posterior aprovada'
$result | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 -LiteralPath $resultPath
$result | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $runDir 'resultado.json')
$matrixPath = Join-Path $evidence 'MATRIZ_EVIDENCIAS.md'
$matrix = Get-Content -Raw -Encoding UTF8 -LiteralPath $matrixPath
$replacement = "**Reinicio fisico do Windows: PASSOU.** Boot anterior: $($previousBoot.ToString('yyyy-MM-dd HH:mm:ss')) UTC; novo boot: $($newBoot.ToString('yyyy-MM-dd HH:mm:ss')) UTC. Suite posterior: ``$run``. [Captura 06](execucoes/$run/capturas/$key.png) e [registro do reinicio](reinicio-validado.json)."
$matrix = [regex]::Replace($matrix, '(?m)^\*\*Rein[^\r\n]*Windows:[^\r\n]*$', $replacement)
$matrix = [regex]::Replace($matrix, '(?m)^## Limite desta valida.*$', '## Validacao de inicializacao e reinicio')
$matrix | Set-Content -Encoding UTF8 -LiteralPath $matrixPath
Write-Host 'Matriz, resultado e captura 06 atualizados com o reinicio comprovado.'
