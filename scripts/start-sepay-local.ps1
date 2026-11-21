param(
    [string]$BankCode,
    [string]$AccountNumber,
    [string]$AccountName,
    [ValidateSet('test', 'live')][string]$Mode = 'test'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$settingsDirectory = Join-Path $repoRoot '.local'
$settingsPath = Join-Path $settingsDirectory 'sepay.json'
$settings = if (Test-Path -LiteralPath $settingsPath) { Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json } else { $null }
if (-not $BankCode) { $BankCode = if ($settings) { $settings.BankCode } else { Read-Host 'Ma ngan hang (vi du VCB, MB, TPB)' } }
if (-not $AccountNumber) { $AccountNumber = if ($settings) { $settings.AccountNumber } else { Read-Host 'So tai khoan nhan tien (Test mode: dung tai khoan thu nghiem SePay)' } }
if (-not $AccountName) { $AccountName = if ($settings) { $settings.AccountName } else { Read-Host 'Ten chu tai khoan' } }
if ([string]::IsNullOrWhiteSpace($BankCode) -or [string]::IsNullOrWhiteSpace($AccountNumber) -or [string]::IsNullOrWhiteSpace($AccountName)) {
    throw 'BankCode, AccountNumber and AccountName are required.'
}
if (-not $env:ConnectionStrings__DefaultConnection) {
    throw 'Set ConnectionStrings__DefaultConnection in this terminal before running this script. See docs/SEPAY_SETUP.md.'
}
if ($settings -and $settings.Mode -ne $Mode) {
    throw 'Use a separate configuration/database for test and live. Rename .local/sepay.json before configuring another mode.'
}
function New-LocalSecret {
    $randomBytes = New-Object byte[] 32
    $randomGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $randomGenerator.GetBytes($randomBytes) }
    finally { $randomGenerator.Dispose() }
    return [BitConverter]::ToString($randomBytes).Replace('-', '')
}
$apiKey = if ($settings) { $settings.WebhookApiKey } else { New-LocalSecret }
$jwtSecret = if ($settings -and $settings.JwtSecret) { $settings.JwtSecret } else { New-LocalSecret }
New-Item -ItemType Directory -Path $settingsDirectory -Force | Out-Null
@{ BankCode = $BankCode; AccountNumber = $AccountNumber; AccountName = $AccountName; Mode = $Mode; WebhookApiKey = $apiKey; JwtSecret = $jwtSecret } |
    ConvertTo-Json | Set-Content -LiteralPath $settingsPath -Encoding UTF8
$env:SePay__BankCode = $BankCode
$env:SePay__AccountNumber = $AccountNumber
$env:SePay__AccountName = $AccountName
$env:SePay__Mode = $Mode
$env:SePay__WebhookApiKey = $apiKey
$apiTokenPath = Join-Path $settingsDirectory 'sepay-api-token.txt'
if (Test-Path -LiteralPath $apiTokenPath) {
    $env:SePay__ApiToken = (Get-Content -LiteralPath $apiTokenPath -Raw).Trim()
}
if (-not $env:Auth__JwtSecret) { $env:Auth__JwtSecret = $jwtSecret }
$env:Payments__EnableDemo = 'false'
Write-Host "SePay mode: $Mode. Webhook path: /api/v1/webhooks/sepay"
Write-Host 'Webhook API key is saved in .local/sepay.json (not tracked by Git). Do not send it in chat.'
$apiProject = Join-Path $repoRoot 'backend/FashionAI.API'
$buildConfiguration = if ($Mode -eq 'live') { 'SePayLive' } else { 'SePayChecks' }
$apiAssembly = Join-Path $apiProject "bin/$buildConfiguration/net10.0/FashionAI.API.dll"
if (-not (Test-Path -LiteralPath $apiAssembly)) {
    dotnet build $apiProject --configuration $buildConfiguration --maxcpucount:1 -p:BuildInParallel=false -v quiet
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
dotnet run --project $apiProject --configuration $buildConfiguration --no-build --launch-profile http
exit $LASTEXITCODE
