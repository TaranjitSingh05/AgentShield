# Start the AgentShield API and dashboard. Does not print secrets.
param(
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrEmpty($env:PYTHONPATH)) {
    $env:PYTHONPATH = $Root
} elseif (($env:PYTHONPATH -split ';') -notcontains $Root) {
    $env:PYTHONPATH = "$Root;$($env:PYTHONPATH)"
}
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Activate = Join-Path $Root ".venv\Scripts\Activate.ps1"
$PidFile = Join-Path $PSScriptRoot ".dev-pids.json"
$LogDir = Join-Path $PSScriptRoot ".dev-logs"
$BackendOut = Join-Path $LogDir "backend.out.log"
$BackendErr = Join-Path $LogDir "backend.err.log"
$DashboardOut = Join-Path $LogDir "dashboard.out.log"
$DashboardErr = Join-Path $LogDir "dashboard.err.log"

function Show-SafeLog {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    Write-Host "---- $([System.IO.Path]::GetFileName($Path)) ----"
    Get-Content -LiteralPath $Path -Tail 40 | ForEach-Object {
        if ($_ -match '(?i)(api_key|secret|token|password)\s*=') {
            Write-Host "[redacted line]"
        } else {
            Write-Host $_
        }
    }
}

function Stop-RecordedProcess {
    param($ProcessId)
    if (-not $ProcessId) { return }
    & cmd.exe /c "taskkill /PID $ProcessId /T /F >nul 2>&1"
}

function Stop-DevProcesses {
    if (-not (Test-Path -LiteralPath $PidFile)) {
        Write-Host "No recorded AgentShield dev processes."
        return
    }
    $recorded = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
    Stop-RecordedProcess $recorded.dashboard
    Stop-RecordedProcess $recorded.backend
    Remove-Item -LiteralPath $PidFile -Force
    Write-Host "Stopped the AgentShield API and dashboard."
}

function Read-BindAddress {
    $printer = Join-Path $PSScriptRoot "print_bind.py"
    $lines = @(& $Python $printer)
    if ($LASTEXITCODE -ne 0 -or $lines.Count -lt 2) {
        throw "Could not read the API bind address from backend/config.py."
    }
    return @{ Host = $lines[0].Trim(); Port = $lines[1].Trim() }
}

function Read-VitePort {
    $viteConfig = Join-Path $Root "frontend\vite.config.js"
    $text = Get-Content -LiteralPath $viteConfig -Raw
    $match = [regex]::Match($text, "port:\s*(\d+)")
    if (-not $match.Success) {
        throw "Could not read the dashboard port from frontend/vite.config.js."
    }
    return $match.Groups[1].Value
}

function Wait-ForUrl {
    param(
        $Process,
        [string]$Url,
        [string]$Label,
        [int]$Seconds,
        [string]$OutLog,
        [string]$ErrLog
    )
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ($Process.HasExited) {
            $Process.Refresh()
            Write-Host "$Label failed to start (exit code $($Process.ExitCode))."
            Show-SafeLog $OutLog
            Show-SafeLog $ErrLog
            return $false
        }
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 300) {
                return $true
            }
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    Write-Host "$Label did not respond at $Url within $Seconds seconds."
    if ($Process.HasExited) {
        Write-Host "$Label exited with code $($Process.ExitCode)."
    }
    Show-SafeLog $OutLog
    Show-SafeLog $ErrLog
    return $false
}

if ($Stop) {
    Stop-DevProcesses
    exit 0
}

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Missing .venv. Create it with the README Python setup, then run this script again."
}
. $Activate

if (Test-Path -LiteralPath $PidFile) {
    $existing = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
    $stillRunning = $false
    foreach ($procId in @($existing.backend, $existing.dashboard)) {
        if ($procId -and (Get-Process -Id $procId -ErrorAction SilentlyContinue)) {
            $stillRunning = $true
        }
    }
    if ($stillRunning) {
        $bind = Read-BindAddress
        $vitePort = Read-VitePort
        $apiRoot = "http://$($bind.Host):$($bind.Port)"
        $dashboardRoot = "http://$($bind.Host):$vitePort/"
        $apiOk = $false
        $dashOk = $false
        try {
            $apiResponse = Invoke-WebRequest -Uri "$apiRoot/health" -UseBasicParsing -TimeoutSec 3
            $apiOk = $apiResponse.StatusCode -ge 200 -and $apiResponse.StatusCode -lt 300
        } catch {
            $apiOk = $false
        }
        try {
            $dashResponse = Invoke-WebRequest -Uri $dashboardRoot -UseBasicParsing -TimeoutSec 3
            $dashOk = $dashResponse.StatusCode -ge 200 -and $dashResponse.StatusCode -lt 300
        } catch {
            $dashOk = $false
        }
        if ($apiOk -and $dashOk) {
            Write-Host "AgentShield is already running."
            Write-Host "API:       $apiRoot"
            Write-Host "Dashboard: $dashboardRoot"
            Write-Host "Stop both with: .\scripts\dev.ps1 -Stop"
            exit 0
        }
        throw "AgentShield dev processes are already recorded but not responding. Stop them with .\scripts\dev.ps1 -Stop"
    }
    Remove-Item -LiteralPath $PidFile -Force
}

$bind = Read-BindAddress
$vitePort = Read-VitePort
$apiRoot = "http://$($bind.Host):$($bind.Port)"
$dashboardRoot = "http://$($bind.Host):$vitePort/"

$nodeModules = Join-Path $Root "frontend\node_modules"
if (-not (Test-Path -LiteralPath $nodeModules)) {
    Write-Host "Installing dashboard dependencies..."
    Push-Location (Join-Path $Root "frontend")
    & npm install
    $installCode = $LASTEXITCODE
    Pop-Location
    if ($installCode -ne 0) {
        throw "npm install failed."
    }
}

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Remove-Item -LiteralPath $BackendOut, $BackendErr, $DashboardOut, $DashboardErr -ErrorAction SilentlyContinue

Write-Host "Starting the API..."
$backend = Start-Process -FilePath $Python -ArgumentList @("-m", "backend") -WorkingDirectory $Root -PassThru -WindowStyle Hidden -RedirectStandardOutput $BackendOut -RedirectStandardError $BackendErr
if (-not (Wait-ForUrl -Process $backend -Url "$apiRoot/health" -Label "Backend" -Seconds 180 -OutLog $BackendOut -ErrLog $BackendErr)) {
    Stop-RecordedProcess $backend.Id
    exit 1
}

Write-Host "Starting the dashboard..."
$launcher = Join-Path $PSScriptRoot "launch_dashboard.py"
$dashboardArgs = '"{0}" {1} {2}' -f $launcher, $bind.Host, $vitePort
$dashboard = Start-Process -FilePath $Python -ArgumentList $dashboardArgs -WorkingDirectory $Root -PassThru -WindowStyle Hidden -RedirectStandardOutput $DashboardOut -RedirectStandardError $DashboardErr
if (-not (Wait-ForUrl -Process $dashboard -Url $dashboardRoot -Label "Dashboard" -Seconds 60 -OutLog $DashboardOut -ErrLog $DashboardErr)) {
    Stop-RecordedProcess $dashboard.Id
    Stop-RecordedProcess $backend.Id
    exit 1
}

@{ backend = $backend.Id; dashboard = $dashboard.Id } | ConvertTo-Json | Set-Content -LiteralPath $PidFile -Encoding utf8
Write-Host "AgentShield is ready."
Write-Host "API:       $apiRoot"
Write-Host "Dashboard: $dashboardRoot"
Write-Host "Stop both with: .\scripts\dev.ps1 -Stop"
