param(
    [Parameter(Mandatory=$true)][string]$Snapshot,
    [string]$Python = 'python'
)
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $projectRoot
try {
    $env:PYTHONPATH = Join-Path $projectRoot 'src'
    & $Python -m globalairbench.cli update $Snapshot
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
