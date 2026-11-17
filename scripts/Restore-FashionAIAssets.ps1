[CmdletBinding()]
param(
    [string]$ModelsPath,
    [string]$RuntimePath,
    [string]$RepoRoot,
    [switch]$VerifyOnly
)
$ErrorActionPreference = 'Stop'
if (-not $RepoRoot) { $RepoRoot = Split-Path -Parent $PSScriptRoot }

function Get-SafePath([string]$Root, [string]$Relative) {
    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
    $full = [IO.Path]::GetFullPath((Join-Path $rootFull $Relative))
    if (-not $full.StartsWith($rootFull + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Path outside selected root: $Relative"
    }
    $cursor = $full
    while ($cursor) {
        if ((Test-Path -LiteralPath $cursor) -and ((Get-Item -LiteralPath $cursor -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Refusing symlink/junction: $cursor"
        }
        $cursor = Split-Path -Parent $cursor
    }
    return $full
}
function Assert-Asset([string]$Path, $Item) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Missing asset: $($Item.destination_in_repo)" }
    if ((Get-Item -LiteralPath $Path).Length -ne $Item.size_bytes -or
        (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Item.sha256) {
        throw "Size/SHA-256 mismatch: $($Item.destination_in_repo)"
    }
}

$groups = @(
    @{ Manifest = 'model-assets.manifest.json'; Source = $ModelsPath },
    @{ Manifest = 'runtime-assets.manifest.json'; Source = $RuntimePath }
)
$plan = @()
$verifiedCounts = @()
foreach ($group in $groups) {
    $manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot $group.Manifest) -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($manifest.files.Count -ne $manifest.total_files) { throw 'Invalid manifest count.' }
    $verifiedCounts += "$($manifest.total_files) files ($($group.Manifest))"
    if (-not $VerifyOnly -and -not $group.Source) { throw 'Specify both -ModelsPath and -RuntimePath (extracted folders).' }
    foreach ($item in $manifest.files) {
        $target = Get-SafePath $RepoRoot $item.destination_in_repo
        if ($VerifyOnly) { Assert-Asset $target $item; continue }
        $source = Get-SafePath $group.Source $item.relative_path
        Assert-Asset $source $item
        $exists = Test-Path -LiteralPath $target
        # Preflight the whole set before copying. Never replace another checkpoint/dataset.
        if ($exists) { Assert-Asset $target $item }
        $plan += @{ Source = $source; Target = $target; Item = $item; Exists = $exists }
    }
}
foreach ($entry in $plan) {
    if (-not $entry.Exists) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $entry.Target) | Out-Null
        [IO.File]::Copy($entry.Source, $entry.Target, $false)
    }
    Assert-Asset $entry.Target $entry.Item
}
Write-Host ('PASS: ' + ($verifiedCounts -join ' + ') + ' match pinned SHA-256 manifests.')
