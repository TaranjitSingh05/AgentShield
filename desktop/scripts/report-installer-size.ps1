# Summarize installer and win-unpacked size by top-level folder.
param(
    [string]$Desktop = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath (Join-Path $Desktop "package.json"))) {
    $Desktop = Split-Path -Parent $PSScriptRoot
}
$Release = Join-Path $Desktop "release"
$Unpacked = Join-Path $Release "win-unpacked"
$Installer = Get-ChildItem -LiteralPath $Release -Filter "AgentShield-*-setup.exe" -File |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

function FolderMB([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return 0 }
    $sum = (Get-ChildItem -LiteralPath $Path -Recurse -File -ErrorAction SilentlyContinue |
        Measure-Object -Property Length -Sum).Sum
    return [math]::Round($sum / 1MB, 1)
}

Write-Host "Installer: $($Installer.Name) = $([math]::Round($Installer.Length / 1MB, 1)) MB"
Write-Host "Unpacked total: $(FolderMB $Unpacked) MB"
Write-Host ""
Write-Host "Largest folders under resources:"
$resources = Join-Path $Unpacked "resources"
Get-ChildItem -LiteralPath $resources -Directory -ErrorAction SilentlyContinue |
    ForEach-Object { [PSCustomObject]@{ Folder = $_.Name; MB = FolderMB $_.FullName } } |
    Sort-Object MB -Descending |
    Format-Table -AutoSize
$torch = Join-Path $resources "python\Lib\site-packages\torch"
if (Test-Path -LiteralPath $torch) {
    Write-Host "WARNING: PyTorch still present ($(FolderMB $torch) MB) — production bundle should not include it."
}
$bert = Join-Path $resources "agentshield\security_engine\ml_engine\artifacts\pretrained_distilbert_prompt_injection_v01"
if (Test-Path -LiteralPath $bert) {
    Write-Host "WARNING: DistilBERT artifact dir still present ($(FolderMB $bert) MB)."
}
$svm = Join-Path $resources "agentshield\security_engine\ml_engine\artifacts\tfidf_linear_svm_calibrated.joblib"
if (Test-Path -LiteralPath $svm) {
    $svmMb = [math]::Round((Get-Item -LiteralPath $svm).Length / 1MB, 2)
    Write-Host "Production SVM joblib: $svmMb MB"
}