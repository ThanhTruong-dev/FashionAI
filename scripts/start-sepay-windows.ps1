param(
    [string]$BankCode,
    [string]$AccountNumber,
    [string]$AccountName,
    [ValidateSet('test', 'live')][string]$Mode = 'test'
)

# Use SQL Server installed on Windows. This script never starts Docker or WSL.
$ErrorActionPreference = 'Stop'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=fashionai_db;Integrated Security=True;Encrypt=True;TrustServerCertificate=True;'
$env:DOTNET_ENVIRONMENT = 'Development'
& (Join-Path $PSScriptRoot 'start-sepay-local.ps1') -BankCode $BankCode -AccountNumber $AccountNumber -AccountName $AccountName -Mode $Mode
exit $LASTEXITCODE
