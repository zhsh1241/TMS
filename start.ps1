param(
    [string]$HostName = "127.0.0.1",
    [int]$Port = 8000,
    [string]$Db = "",
    [string]$State = "",
    [string]$AiConfig = "",
    [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
$RuntimeDir = Join-Path $RepoRoot ".omx\runtime"
$RuntimeSuffix = if ($Port -eq 8000) { "" } else { "-$Port" }
$PidFileName = "gtms-api$RuntimeSuffix.pid"
$PidFile = Join-Path $RuntimeDir $PidFileName
$StdoutLog = Join-Path $RuntimeDir "gtms-api$RuntimeSuffix.out.log"
$StderrLog = Join-Path $RuntimeDir "gtms-api$RuntimeSuffix.err.log"
$Url = "http://${HostName}:${Port}/"
$HealthUrl = "http://${HostName}:${Port}/api/health"

function Test-CommandExists {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-ListeningProcess {
    param([int]$LocalPort)
    try {
        return Get-NetTCPConnection -LocalPort $LocalPort -State Listen -ErrorAction SilentlyContinue |
            Select-Object -First 1
    } catch {
        return $null
    }
}

function Wait-ForHealth {
    param([string]$HealthEndpoint, [int]$TimeoutSeconds = 20)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $HealthEndpoint -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) {
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

Set-Location $RepoRoot
New-Item -ItemType Directory -Force -Path $RuntimeDir | Out-Null

if (-not (Test-CommandExists "python")) {
    throw "Cannot find 'python' on PATH. Please install Python 3 and try again."
}

$existingListener = Get-ListeningProcess -LocalPort $Port
if ($existingListener) {
    $process = Get-Process -Id $existingListener.OwningProcess -ErrorAction SilentlyContinue
    Write-Host "Port $Port is already in use by PID $($existingListener.OwningProcess) ($($process.ProcessName))."
    Write-Host "If this is the GTMS app, open: $Url"
    exit 0
}

$dependencyCheck = @'
import fastapi
import uvicorn
print("ok")
'@ | python -

if ($LASTEXITCODE -ne 0 -or $dependencyCheck.Trim() -ne "ok") {
    throw "Python dependencies are missing. Expected packages include fastapi and uvicorn."
}

if (Test-Path $StdoutLog) { Clear-Content $StdoutLog }
if (Test-Path $StderrLog) { Clear-Content $StderrLog }

$arguments = @("-m", "gtms_api", "--host", $HostName, "--port", "$Port")
if ($Db) { $arguments += @("--db", $Db) }
if ($State) { $arguments += @("--state", $State) }
if ($AiConfig) { $arguments += @("--ai-config", $AiConfig) }

$previousPythonPath = $env:PYTHONPATH
$srcPath = Join-Path $RepoRoot "src"
if ($previousPythonPath) {
    $env:PYTHONPATH = "$srcPath;$previousPythonPath"
} else {
    $env:PYTHONPATH = $srcPath
}

try {
    $process = Start-Process `
        -FilePath "python" `
        -ArgumentList $arguments `
        -WorkingDirectory $RepoRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $StdoutLog `
        -RedirectStandardError $StderrLog `
        -PassThru
} finally {
    $env:PYTHONPATH = $previousPythonPath
}

$process.Id | Set-Content $PidFile
Write-Host "Starting GTMS app..."
Write-Host "PID: $($process.Id)"
Write-Host "URL: $Url"

if (-not (Wait-ForHealth -HealthEndpoint $HealthUrl -TimeoutSeconds 20)) {
    Write-Host "Startup health check did not pass. Recent logs:"
    Write-Host "--- stdout ---"
    if (Test-Path $StdoutLog) { Get-Content $StdoutLog -Tail 30 }
    Write-Host "--- stderr ---"
    if (Test-Path $StderrLog) { Get-Content $StderrLog -Tail 30 }
    exit 1
}

Write-Host "GTMS app is running."
Write-Host "Health: $HealthUrl"
Write-Host "Logs:"
Write-Host "  $StdoutLog"
Write-Host "  $StderrLog"

if ($OpenBrowser) {
    Start-Process $Url
}
