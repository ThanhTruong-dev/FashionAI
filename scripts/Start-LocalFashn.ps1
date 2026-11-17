[CmdletBinding()]
param([int]$Port=18001, [int]$Threads=8, [double]$MinAvailableMemoryGiB=1.5, [switch]$DynamicInt8)
$ErrorActionPreference='Stop'
$taskRoot=Split-Path -Parent $PSScriptRoot
$aiRoot=Join-Path $taskRoot 'ai-service'
$pythonPath=Join-Path $aiRoot '.venv/Scripts/python.exe'
$keyPath=Join-Path $aiRoot 'uploads/local_fashn_runtime.key'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Missing ai-service Python environment.' }
if (-not (Test-Path -LiteralPath $keyPath)) {
    $bytes=New-Object byte[] 32
    $rng=[Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $key=[BitConverter]::ToString($bytes).Replace('-','').ToLowerInvariant()
    [IO.File]::WriteAllText($keyPath,$key,(New-Object Text.UTF8Encoding($false)))
}
$key=[IO.File]::ReadAllText($keyPath).Trim([char]0xFEFF).Trim()
try {
    $health=Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -Headers @{'X-Local-Fashn-Key'=$key} -TimeoutSec 2
    if ($health.service -eq 'fashn_local') { Write-Host "Local FASHN already running on port $Port."; return }
} catch { }
$env:PYTHONPATH=$aiRoot
$env:LOCAL_FASHN_THREADS="$Threads"
$env:LOCAL_FASHN_MIN_AVAILABLE_MEMORY_GIB="$MinAvailableMemoryGiB"
$env:LOCAL_FASHN_DYNAMIC_INT8=if ($DynamicInt8) {'1'} else {'0'}
$env:PYTHONDONTWRITEBYTECODE='1'
$log=Join-Path $aiRoot 'uploads/local_fashn_server.log'
$errLog=Join-Path $aiRoot 'uploads/local_fashn_server.stderr.log'
$process=Start-Process -FilePath $pythonPath -ArgumentList @('-B','-m','uvicorn','experiments.local_fashn_cpu.server:app','--host','0.0.0.0','--port',"$Port") -WorkingDirectory $aiRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError $errLog
$process.Id | Set-Content -LiteralPath (Join-Path $aiRoot 'uploads/local_fashn_server.pid')
Write-Host "Started local FASHN worker server on port $Port (PID $($process.Id)). Photos stay on this computer."

