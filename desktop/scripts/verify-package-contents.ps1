# Scan staged or unpacked desktop payloads for secrets, test datasets, and forbidden models.
# Does not read or print .env file contents.

param(
    [Parameter(Mandatory = $true)]
    [string[]]$Roots
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ForbiddenNames = @(".env", "credentials.json")
$ForbiddenGlob = @(
    "*\tests\data\*",
    "*\research\data\*",
    "*\heldout_errors.csv",
    "*\tests\data\heldout.csv"
)
$ForbiddenDirNames = @(
    "pretrained_distilbert_prompt_injection_v01"
)
$RequiredRelative = @(
    "security_engine\ml_engine\artifacts\tfidf_linear_svm_calibrated.joblib",
    "docs\THIRD_PARTY.md"
)

$issues = [System.Collections.Generic.List[string]]::new()

function Find-AgentShieldRoot {
    param([string]$Root)
    $direct = Join-Path $Root "security_engine"
    if (Test-Path -LiteralPath $direct) { return $Root }
    $nested = Join-Path $Root "agentshield"
    if (Test-Path -LiteralPath (Join-Path $nested "security_engine")) { return $nested }
    $resources = Join-Path $Root "resources\agentshield"
    if (Test-Path -LiteralPath (Join-Path $resources "security_engine")) { return $resources }
    return $null
}

function Test-Tree {
    param([string]$Root)
    if (-not (Test-Path -LiteralPath $Root)) {
        $issues.Add("Missing path: $Root")
        return
    }
    foreach ($name in $ForbiddenNames) {
        Get-ChildItem -LiteralPath $Root -Recurse -Force -Filter $name -File -ErrorAction SilentlyContinue | ForEach-Object {
            $issues.Add("Forbidden file: $($_.FullName)")
        }
    }
    foreach ($pattern in $ForbiddenGlob) {
        Get-ChildItem -LiteralPath $Root -Recurse -Force -File -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -like $pattern } |
            ForEach-Object { $issues.Add("Test data file: $($_.FullName)") }
    }
    foreach ($dirName in $ForbiddenDirNames) {
        Get-ChildItem -LiteralPath $Root -Recurse -Force -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -eq $dirName } |
            ForEach-Object { $issues.Add("Forbidden DistilBERT artifact directory: $($_.FullName)") }
    }
    Get-ChildItem -LiteralPath $Root -Recurse -Force -File -Filter "model.safetensors" -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\site-packages\\' } |
        ForEach-Object { $issues.Add("Forbidden transformer weights: $($_.FullName)") }
    Get-ChildItem -LiteralPath $Root -Recurse -Force -File -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Extension -match '^\.(pem|key|p12|pfx)$' -and
            $_.FullName -notmatch '\\site-packages\\' -and
            $_.Name -ne 'cacert.pem'
        } |
        ForEach-Object { $issues.Add("Key material: $($_.FullName)") }

    $agentshield = Find-AgentShieldRoot $Root
    if ($agentshield) {
        foreach ($rel in $RequiredRelative) {
            $path = Join-Path $agentshield $rel
            if (-not (Test-Path -LiteralPath $path)) {
                $issues.Add("Required file missing: $path")
            }
        }
    }
}

foreach ($root in $Roots) {
    Test-Tree $root
}

if ($issues.Count -gt 0) {
    foreach ($line in $issues) { Write-Host $line }
    throw "Package verification failed with $($issues.Count) issue(s)."
}

Write-Host "Package verification passed for $($Roots.Count) root(s)."