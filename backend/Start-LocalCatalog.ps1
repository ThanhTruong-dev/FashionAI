param(
    [string]$Server = 'localhost',
    [string]$Database = 'EcommerceSellerStudio',
    [string]$Email = 'merchant@fashionai.local'
)
$ErrorActionPreference = 'Stop'
$password = Read-Host 'Set catalog login password (at least 12 characters)' -AsSecureString
$plainPassword = [System.Net.NetworkCredential]::new('', $password).Password
if ($plainPassword.Length -lt 12) { throw 'Password must contain at least 12 characters.' }
$previousConnection = $env:ConnectionStrings__DefaultConnection
$previousEmail = $env:CatalogLogin__Email
$previousPassword = $env:CatalogLogin__Password
try {
    $connection = [System.Data.SqlClient.SqlConnectionStringBuilder]::new()
    $connection['Data Source'] = $Server
    $connection['Initial Catalog'] = $Database
    $connection['Integrated Security'] = $true
    $connection['Encrypt'] = $true
    $connection['TrustServerCertificate'] = $true
    $env:ConnectionStrings__DefaultConnection = $connection.ConnectionString
    $env:CatalogLogin__Email = $Email
    $env:CatalogLogin__Password = $plainPassword
    Write-Host "API: http://localhost:5000 | Login: $Email"
    & dotnet run --project (Join-Path $PSScriptRoot 'FashionAI.API') --launch-profile http
}
finally {
    $env:ConnectionStrings__DefaultConnection = $previousConnection
    $env:CatalogLogin__Email = $previousEmail
    $env:CatalogLogin__Password = $previousPassword
    $plainPassword = $null
}
