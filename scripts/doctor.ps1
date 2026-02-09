$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot

try {
    $activateCandidates = @(
        (Join-Path $repoRoot ".venv\Scripts\Activate.ps1"),
        (Join-Path $repoRoot "venv\Scripts\Activate.ps1")
    )

    $activated = $false
    foreach ($candidate in $activateCandidates) {
        if (Test-Path $candidate) {
            . $candidate
            Write-Host "Activated virtual environment: $candidate"
            $activated = $true
            break
        }
    }

    if (-not $activated) {
        Write-Warning "No virtual environment found (.venv or venv)."
        Write-Host "Create one with: py -3.10 -m venv .venv"
        Write-Host "Activate with: .\.venv\Scripts\Activate.ps1"
    }

    python -m kaguya.doctor
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
