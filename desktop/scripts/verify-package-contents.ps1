# Scan staged or unpacked desktop payloads for secrets and test datasets.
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

$issues = [System.Collections.Generic.List[string]]::new()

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
    Get-ChildItem -LiteralPath $Root -Recurse -Force -File -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Extension -match '^\.(pem|key|p12|pfx)$' -and
            $_.FullName -notmatch '\\site-packages\\' -and
            $_.Name -ne 'cacert.pem'
        } |
        ForEach-Object { $issues.Add("Key material: $($_.FullName)") }
}

foreach ($root in $Roots) {
    Test-Tree $root
}

if ($issues.Count -gt 0) {
    foreach ($line in $issues) { Write-Host $line }
    throw "Package verification failed with $($issues.Count) issue(s)."
}

Write-Host "Package verification passed for $($Roots.Count) root(s)."