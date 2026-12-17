# Windows PowerShell 5.1 et PowerShell 7. -Ouvrir reste accepté pour les anciens raccourcis.
[CmdletBinding()]
param([switch]$Ouvrir, [switch]$SansNavigateur)

$ErrorActionPreference = 'Stop'
try {
    $lanceur = Join-Path $PSScriptRoot 'lanceur_local.py'
    if (-not (Test-Path -LiteralPath $lanceur -PathType Leaf)) {
        throw 'Fichier lanceur_local.py absent du dossier WORKREPÈRE.'
    }
    # Préférer le Python du projet. Certains postes possèdent plusieurs py.exe.
    $candidats = @((Join-Path $PSScriptRoot '.venv\Scripts\python.exe'))
    if ($env:VIRTUAL_ENV) { $candidats += Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe' }
    $candidats += @(Get-ChildItem "$env:LOCALAPPDATA\Python\pythoncore-*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -ExpandProperty FullName)
    $candidats += @(Get-Command py.exe,python.exe -All -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Source)
    $python = $null
    foreach ($exe in ($candidats | Select-Object -Unique)) {
        if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { continue }
        try {
            $chemin = & $exe -I -B -c 'import sys, uvicorn, fastapi, pymongo, dotenv, pandas; print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $chemin) { $python = $chemin; break }
        } catch { continue }
    }
    if (-not $python) {
        throw 'Python ou dépendances introuvables. Vérifiez Python 3 et les paquets de requirements.txt (voir README).'
    }
    $options = @()
    if ($SansNavigateur) { $options += '--sans-navigateur' }
    & $python -I -B $lanceur @options
    exit $LASTEXITCODE
} catch {
    Write-Host "Démarrage impossible : $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
