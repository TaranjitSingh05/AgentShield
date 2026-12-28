# Build the Windows NSIS installer (no portable zip — zip builds hung on large payloads).

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Desktop = Split-Path -Parent $PSScriptRoot
$Root = Split-Path -Parent $Desktop
Set-Location $Desktop

$WinstallerRoot = Join-Path $Desktop "node_modules\electron-winstaller"
$Winstaller = Join-Path $WinstallerRoot "script\select-7z-arch.js"
if (Test-Path -LiteralPath $Winstaller) {
    Write-Host "==> Select 7-Zip binary for NSIS"
    Push-Location $WinstallerRoot
    try {
        & node .\script\select-7z-arch.js
        if ($LASTEXITCODE -ne 0) { throw "select-7z-arch.js failed." }
    }
    finally {
        Pop-Location
    }
}

Write-Host "==> Generate application icon"
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Py)) { throw "Project .venv is required to generate the icon." }
& $Py (Join-Path $Desktop "scripts\generate-icon.py")

Write-Host "==> Stage Windows resources"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Desktop "scripts\prepare-windows-resources.ps1")
if ($LASTEXITCODE -ne 0) { throw "prepare-windows-resources.ps1 failed." }

$stagingAgentshield = Join-Path $Desktop "staging\agentshield"
Write-Host "==> Verify staged payload"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Desktop "scripts\verify-package-contents.ps1") `
    -Roots @($stagingAgentshield)
if ($LASTEXITCODE -ne 0) { throw "Staged payload verification failed." }

$env:CSC_IDENTITY_AUTO_DISCOVERY = "false"
$env:WIN_CSC_LINK = ""
$env:WIN_CSC_KEY_PASSWORD = ""

Write-Host "==> electron-builder win-unpacked"
& npx --no-install electron-builder --win dir --publish never
if ($LASTEXITCODE -ne 0) { throw "electron-builder dir target failed." }

Write-Host "==> electron-builder NSIS (prepackaged; may take several minutes on large payloads)"
& npx --no-install electron-builder --win nsis --publish never --prepackaged release/win-unpacked
if ($LASTEXITCODE -ne 0) { throw "electron-builder NSIS failed." }

$unpacked = Join-Path $Desktop "release\win-unpacked"
Write-Host "==> Verify unpacked install"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Desktop "scripts\verify-package-contents.ps1") `
    -Roots @($unpacked)
if ($LASTEXITCODE -ne 0) { throw "Unpacked verification failed." }

$installer = Get-ChildItem -LiteralPath (Join-Path $Desktop "release") -Filter "AgentShield-*-setup.exe" -File |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if (-not $installer) {
  $installer = Get-ChildItem -LiteralPath (Join-Path $Desktop "release") -Filter "*Setup*.exe" -File |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
}
if (-not $installer) { throw "NSIS installer .exe was not produced under desktop/release." }

$hashPath = "$($installer.FullName).sha256"
$hash = (Get-FileHash -LiteralPath $installer.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
Set-Content -LiteralPath $hashPath -Value "$hash  $($installer.Name)" -Encoding ascii
Write-Host "Installer: $($installer.FullName) ($([math]::Round($installer.Length / 1MB, 2)) MB)"
Write-Host "SHA-256 written to $hashPath"