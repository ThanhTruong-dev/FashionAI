param(
    [ValidateSet('inspect', 'migrate', 'verify', 'model')]
    [string]$Command = 'inspect'
)

$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path -Parent $PSScriptRoot
$repositoryRoot = Split-Path -Parent $backendRoot
$previousEnvironment = $env:DOTNET_ENVIRONMENT
$previousConnection = $env:ConnectionStrings__DefaultConnection

if (($env:DOTNET_ENVIRONMENT -and $env:DOTNET_ENVIRONMENT -ne 'Development') -or
    ($env:ASPNETCORE_ENVIRONMENT -and $env:ASPNETCORE_ENVIRONMENT -ne 'Development')) {
    throw 'Refusing database tools outside Development.'
}

try {
    $env:DOTNET_ENVIRONMENT = 'Development'
    if ($Command -ne 'model' -and -not $env:ConnectionStrings__DefaultConnection) {
        # Read the existing Compose development configuration. Never print credentials.
        $composeJson = & docker compose -f (Join-Path $repositoryRoot 'docker-compose.yml') config --format json
        if ($LASTEXITCODE -ne 0) { throw 'Could not read the FashionAI development Compose configuration.' }
        $compose = $composeJson | ConvertFrom-Json
        $connection = New-Object System.Data.SqlClient.SqlConnectionStringBuilder
        $connection['Data Source'] = 'localhost,1433'
        $connection['Initial Catalog'] = 'fashionai_db'
        $connection['User ID'] = 'sa'
        $connection['Password'] = $compose.services.sqlserver.environment.MSSQL_SA_PASSWORD
        $connection['Encrypt'] = $true
        $connection['TrustServerCertificate'] = $true
        $connection['Connect Timeout'] = 10
        $env:ConnectionStrings__DefaultConnection = $connection.ConnectionString
    }

    $databaseToolsProject = Join-Path $backendRoot 'FashionAI.DatabaseTools\FashionAI.DatabaseTools.csproj'
    & dotnet build $databaseToolsProject --no-restore -m:1
    if ($LASTEXITCODE -ne 0) { throw 'Could not build the latest FashionAI database tools.' }

    & dotnet run --project $databaseToolsProject --no-build -- $Command
    if ($LASTEXITCODE -ne 0) { throw "Database command '$Command' failed; see the output above." }
}
finally {
    $env:DOTNET_ENVIRONMENT = $previousEnvironment
    $env:ConnectionStrings__DefaultConnection = $previousConnection
}
