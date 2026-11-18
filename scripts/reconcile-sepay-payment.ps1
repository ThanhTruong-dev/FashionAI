param(
    [string]$OrderCode = 'FA2189A6461F064C138EBD9757AFD9F19E',
    [long]$TransactionId = 100394851
)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$tokenPath = Join-Path $repoRoot '.local/sepay-api-token.txt'
if (-not(Test-Path -LiteralPath $tokenPath) -or [string]::IsNullOrWhiteSpace((Get-Content -LiteralPath $tokenPath -Raw))) {
    throw 'Save your SePay LIVE API Token in .local/sepay-api-token.txt first. Do not send it in chat.'
}
Set-Location -LiteralPath $repoRoot
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=fashionai_db;Integrated Security=True;Encrypt=True;TrustServerCertificate=True;'
$project = Join-Path $repoRoot 'backend/FashionAI.PaymentReconcile'
dotnet build $project --configuration SePayReconcile --maxcpucount:1 -p:BuildInParallel=false -v quiet
if($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
dotnet run --project $project --configuration SePayReconcile --no-build -- $OrderCode $TransactionId
exit $LASTEXITCODE
