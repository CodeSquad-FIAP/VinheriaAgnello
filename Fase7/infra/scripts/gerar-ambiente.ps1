$ErrorActionPreference = "Stop"

$infra = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $infra ".env"
$examplePath = Join-Path $infra ".env.example"
$certDir = Join-Path $infra "certs"
$pfxPath = Join-Path $certDir "catalogo.pfx"
$crtPath = Join-Path $certDir "catalogo.crt"

if (-not (Test-Path $examplePath)) {
    throw "Arquivo .env.example nao encontrado."
}

$existing = @($envPath, $pfxPath, $crtPath) |
    Where-Object { Test-Path $_ }

if ($existing.Count -eq 3) {
    Write-Host "Ambiente ja configurado. Nenhum arquivo foi alterado."
    exit 0
}

if ($existing.Count -gt 0) {
    throw "Configuracao parcial encontrada. Confira .env e certs antes de continuar."
}

function New-RandomSecret {
    param([int]$ByteCount = 32)

    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()

    try {
        $rng.GetBytes($bytes)
    }
    finally {
        $rng.Dispose()
    }

    return [Convert]::ToBase64String($bytes)
}

New-Item -ItemType Directory -Path $certDir -Force | Out-Null

$jwtSecret = New-RandomSecret 48
$clientPassword = New-RandomSecret 32
$tlsPassword = New-RandomSecret 32

$cert = $null

try {
    $cert = New-SelfSignedCertificate `
        -DnsName "catalogo.vinheria.local" `
        -CertStoreLocation "Cert:\CurrentUser\My" `
        -Type SSLServerAuthentication `
        -KeyAlgorithm RSA `
        -KeyLength 2048 `
        -KeyExportPolicy Exportable `
        -HashAlgorithm SHA256 `
        -NotAfter (Get-Date).AddYears(1)

    $securePassword = ConvertTo-SecureString `
        -String $tlsPassword `
        -AsPlainText `
        -Force

    Export-PfxCertificate `
        -Cert $cert `
        -FilePath $pfxPath `
        -Password $securePassword | Out-Null

    $base64 = [Convert]::ToBase64String(
        $cert.RawData,
        [Base64FormattingOptions]::InsertLineBreaks
    )

    $pem = "-----BEGIN CERTIFICATE-----`n" +
           $base64 +
           "`n-----END CERTIFICATE-----`n"

    [System.IO.File]::WriteAllText(
        $crtPath,
        $pem,
        [System.Text.Encoding]::ASCII
    )

    $envContent = @"
JWT_SECRET=$jwtSecret
JWT_CLIENT_ID=pedidos-api
JWT_CLIENT_PASSWORD=$clientPassword
TLS_CERT_PASSWORD=$tlsPassword
"@

    [System.IO.File]::WriteAllText(
        $envPath,
        $envContent + [Environment]::NewLine,
        (New-Object System.Text.UTF8Encoding($false))
    )

    Write-Host "Ambiente configurado com sucesso!"
    Write-Host "Credenciais e certificado HTTPS gerados."
    Write-Host "Certificado para: catalogo.vinheria.local"
}
catch {
    Remove-Item $pfxPath, $crtPath, $envPath `
        -Force -ErrorAction SilentlyContinue
    throw
}
finally {
    if ($null -ne $cert) {
        Remove-Item "Cert:\CurrentUser\My\$($cert.Thumbprint)" `
            -ErrorAction SilentlyContinue
    }
}
