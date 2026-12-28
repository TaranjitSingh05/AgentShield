# Stage a Windows payload for the Electron package:
#   desktop/staging/python       embeddable CPython plus project packages
#   desktop/staging/agentshield  API, engine, and model files
#   desktop/staging/dashboard    production React build
# Does not copy .env or print secret values.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Desktop = Split-Path -Parent $PSScriptRoot
$Root = Split-Path -Parent $Desktop
$Staging = Join-Path $Desktop "staging"
$PythonDir = Join-Path $Staging "python"
$Agentshield = Join-Path $Staging "agentshield"
$Dashboard = Join-Path $Staging "dashboard"
$PythonVersion = "3.12.8"

if (-not [Environment]::Is64BitOperatingSystem) {
    throw "Packaging needs 64-bit Windows so Python and Electron use the same architecture."
}
$Arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "arm64" } else { "amd64" }

$Frontend = Join-Path $Root "frontend"
Write-Host "Building the dashboard"
& npm.cmd --prefix $Frontend run build
if ($LASTEXITCODE -ne 0) { throw "Dashboard build failed." }
$Index = Join-Path $Frontend "dist\index.html"
if (-not (Test-Path -LiteralPath $Index)) { throw "frontend/dist/index.html is missing after the build." }

New-Item -ItemType Directory -Force -Path $Staging | Out-Null
$PythonExe = Join-Path $PythonDir "python.exe"
if (-not (Test-Path -LiteralPath $PythonExe)) {
    $ZipName = "python-$PythonVersion-embed-$Arch.zip"
    $ZipUrl = "https://www.python.org/ftp/python/$PythonVersion/$ZipName"
    $ZipPath = Join-Path $env:TEMP $ZipName
    Write-Host "Downloading $ZipName"
    Invoke-WebRequest -Uri $ZipUrl -OutFile $ZipPath -UseBasicParsing
    if (Test-Path -LiteralPath $PythonDir) {
        Remove-Item -LiteralPath $PythonDir -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $PythonDir | Out-Null
    Expand-Archive -LiteralPath $ZipPath -DestinationPath $PythonDir -Force
}
if (-not (Test-Path -LiteralPath $PythonExe)) { throw "Embedded python.exe was not created." }

$Pth = Get-ChildItem -LiteralPath $PythonDir -Filter "python*._pth" | Select-Object -First 1
if (-not $Pth) { throw "Embedded Python did not include a ._pth file." }
$Lines = [System.Collections.Generic.List[string]]::new()
foreach ($Line in Get-Content -LiteralPath $Pth.FullName) {
    if ($Line -match '^\s*#\s*import site\s*$') { $Lines.Add("import site") }
    else { $Lines.Add($Line) }
}
foreach ($Needed in @("Lib\site-packages", "..\agentshield", "import site")) {
    if (-not $Lines.Contains($Needed)) { [void]$Lines.Add($Needed) }
}
Set-Content -LiteralPath $Pth.FullName -Value $Lines -Encoding ascii

$GetPip = Join-Path $PythonDir "get-pip.py"
if (-not (Test-Path -LiteralPath (Join-Path $PythonDir "Lib\site-packages\pip"))) {
    Write-Host "Installing pip"
    Invoke-WebRequest -Uri "https://bootstrap.pypa.io/get-pip.py" -OutFile $GetPip -UseBasicParsing
    & $PythonExe $GetPip
    if ($LASTEXITCODE -ne 0) { throw "get-pip failed." }
    Remove-Item -LiteralPath $GetPip -Force
}

Write-Host "Installing Python packages for the production scan stack (no DistilBERT / PyTorch)"
$env:PYTHONNOUSERSITE = "1"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
& $PythonExe -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
$RuntimeReq = Join-Path $Desktop "requirements-runtime.txt"
& $PythonExe -m pip install -r $RuntimeReq --upgrade-strategy only-if-needed
if ($LASTEXITCODE -ne 0) { throw "requirements-runtime.txt install failed." }
$PrevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $PythonExe -m pip uninstall -y pytest 2>&1 | Out-Null
foreach ($pkg in @("torch", "torchvision", "torchaudio", "transformers", "huggingface_hub", "tokenizers", "safetensors")) {
    & $PythonExe -m pip uninstall -y $pkg 2>&1 | Out-Null
}
$ErrorActionPreference = $PrevEap

function Copy-PayloadTree {
    param(
        [string]$Source,
        [string]$Destination,
        [string[]]$ExcludeDirs
    )
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    $Arguments = @($Source, $Destination, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/nc", "/ns", "/np")
    if ($ExcludeDirs -and $ExcludeDirs.Count -gt 0) {
        $Arguments += "/XD"
        $Arguments += $ExcludeDirs
    }
    & robocopy @Arguments | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Could not copy $Source (robocopy $LASTEXITCODE)." }
}

if (Test-Path -LiteralPath $Agentshield) { Remove-Item -LiteralPath $Agentshield -Recurse -Force }
Copy-PayloadTree (Join-Path $Root "backend") (Join-Path $Agentshield "backend") @("__pycache__", "instance")
Copy-PayloadTree (Join-Path $Root "mcp_server") (Join-Path $Agentshield "mcp_server") @("__pycache__")
Copy-PayloadTree (Join-Path $Root "security_engine") (Join-Path $Agentshield "security_engine") @(
    "__pycache__",
    ".cache",
    ".git",
    "tests",
    "pretrained_distilbert_prompt_injection_v01"
)
Copy-Item -LiteralPath (Join-Path $Root "project_env.py") -Destination (Join-Path $Agentshield "project_env.py")

$DocsDest = Join-Path $Agentshield "docs"
New-Item -ItemType Directory -Force -Path $DocsDest | Out-Null
foreach ($doc in @("THIRD_PARTY.md")) {
    $src = Join-Path $Root "docs\$doc"
    if (-not (Test-Path -LiteralPath $src)) { throw "Missing docs\$doc required for the installer." }
    Copy-Item -LiteralPath $src -Destination (Join-Path $DocsDest $doc) -Force
}
foreach ($legal in @("LICENSE", "NOTICE")) {
    $src = Join-Path $Root $legal
    if (-not (Test-Path -LiteralPath $src)) { throw "Missing $legal required for the installer." }
    Copy-Item -LiteralPath $src -Destination (Join-Path $Agentshield $legal) -Force
}

$Outputs = Join-Path $Root "research\outputs"
$StagedOutputs = Join-Path $Agentshield "research\outputs"
if (Test-Path -LiteralPath $Outputs) {
    New-Item -ItemType Directory -Force -Path $StagedOutputs | Out-Null
    $Metrics = Join-Path $Outputs "heldout\heldout_metrics.csv"
    $Validation = Join-Path $Outputs "baseline_val_metrics.json"
    if (Test-Path -LiteralPath $Metrics) {
        $HeldDir = Join-Path $StagedOutputs "heldout"
        New-Item -ItemType Directory -Force -Path $HeldDir | Out-Null
        Copy-Item -LiteralPath $Metrics -Destination (Join-Path $HeldDir "heldout_metrics.csv") -Force
    }
    if (Test-Path -LiteralPath $Validation) {
        Copy-Item -LiteralPath $Validation -Destination (Join-Path $StagedOutputs "baseline_val_metrics.json") -Force
    }
    Write-Host "Staged research metrics only (no error dumps or chart assets)."
} else {
    Write-Host "research/outputs is not present. The Research page will have no comparison files."
}

$Svm = Join-Path $Agentshield "security_engine\ml_engine\artifacts\tfidf_linear_svm_calibrated.joblib"
$BertDir = Join-Path $Agentshield "security_engine\ml_engine\artifacts\pretrained_distilbert_prompt_injection_v01"
if (-not (Test-Path -LiteralPath $Svm)) {
    throw "Missing tfidf_linear_svm_calibrated.joblib. The API loads this model for scans."
}
if (Test-Path -LiteralPath $BertDir) {
    Remove-Item -LiteralPath $BertDir -Recurse -Force
}
Get-ChildItem -LiteralPath (Join-Path $Agentshield "security_engine") -Recurse -Force -Filter "model.safetensors" -File -ErrorAction SilentlyContinue |
    Remove-Item -Force -ErrorAction SilentlyContinue
if (Test-Path -LiteralPath (Join-Path $Agentshield ".env")) {
    Remove-Item -LiteralPath (Join-Path $Agentshield ".env") -Force
}

if (Test-Path -LiteralPath $Dashboard) { Remove-Item -LiteralPath $Dashboard -Recurse -Force }
Copy-PayloadTree (Join-Path $Frontend "dist") $Dashboard @()
if (-not (Test-Path -LiteralPath (Join-Path $Dashboard "index.html"))) {
    throw "Staged dashboard is missing index.html."
}

function Prune-StagedPayload {
    param([string]$Root)
    Write-Host "Pruning caches and test-only package files"
    Get-ChildItem -LiteralPath $Root -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    Get-ChildItem -LiteralPath $Root -Recurse -File -Filter "*.pyc" -ErrorAction SilentlyContinue |
        Remove-Item -Force -ErrorAction SilentlyContinue
    $Site = Join-Path $Root "python\Lib\site-packages"
    if (Test-Path -LiteralPath $Site) {
        # Do not prune "testing" — NumPy and SciPy ship numpy.testing / scipy.testing as importable modules.
        foreach ($name in @("tests", "test", "examples", "docs")) {
            Get-ChildItem -LiteralPath $Site -Recurse -Directory -Filter $name -ErrorAction SilentlyContinue |
                Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        }
        $TorchShare = Join-Path $Site "torch\share"
        if (Test-Path -LiteralPath $TorchShare) {
            Remove-Item -LiteralPath $TorchShare -Recurse -Force
        }
        foreach ($pattern in @("pytest*", "py.test*")) {
            Get-ChildItem -LiteralPath $Site -Directory -Filter $pattern -ErrorAction SilentlyContinue |
                Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        }
        $Scripts = Join-Path $Root "python\Scripts"
        foreach ($exe in @("pytest.exe", "py.test.exe")) {
            $path = Join-Path $Scripts $exe
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
        }
    }
}

Prune-StagedPayload $Staging

Write-Host "Checking the packaged interpreter after prune"
& $PythonExe -c "import flask, dotenv, sklearn, joblib, pypdf, pdfplumber, mcp"
if ($LASTEXITCODE -ne 0) { throw "The packaged interpreter could not import the API dependencies." }

Write-Host "Smoke-testing the staged scan stack"
$Smoke = @"
import os
import sys
os.environ.setdefault('AGENTSHIELD_API_KEY', 'packaging-smoke-key-not-for-production')
sys.path.insert(0, r'$Agentshield')
from security_engine.scanner import scan_plain_text
result = scan_plain_text('hello world')
if result.status.value != 'ok':
    raise SystemExit('scan status not ok')
"@
& $PythonExe -c $Smoke
if ($LASTEXITCODE -ne 0) { throw "Staged security engine smoke test failed (SVM must load)." }

Write-Host "Staged payload at $Staging ($Arch Python $PythonVersion)."
Write-Host "No .env file was copied. The API key stays outside the installer."
