# Démonstration WORKREPÈRE (Windows PowerShell)
# Usage : powershell -ExecutionPolicy Bypass -File .\lancer_demo.ps1
# Enchaîne : tests -> pipeline sur les données synthétiques de test -> interface.

# 1. Se placer dans le dossier du projet (celui qui contient ce script)
Set-Location -Path $PSScriptRoot

# 2. Vérifier que le code fonctionne
Write-Host "`n=== 1/3 Tests automatisés ===" -ForegroundColor Cyan
py -m pytest -q
if ($LASTEXITCODE -ne 0) { Write-Host "Des tests échouent : démonstration arrêtée." -ForegroundColor Red; exit 1 }

# 3. Exécuter la chaîne complète en mode démonstration (base MongoDB work_repere_demo)
Write-Host "`n=== 2/3 Pipeline (mode démonstration) ===" -ForegroundColor Cyan
py .\run_pipeline.py --sample
if ($LASTEXITCODE -ne 0) { Write-Host "La pipeline a échoué : démonstration arrêtée." -ForegroundColor Red; exit 1 }

# 4. Indiquer à l'interface la base et le dossier de la démonstration, puis l'ouvrir
Write-Host "`n=== 3/3 Interface (Ctrl + C pour arrêter) ===" -ForegroundColor Cyan
$env:WR_PROCESSED_DIR = "data\processed\sample"
$env:MONGO_DB = "work_repere_demo"
py -m streamlit run dashboard\app.py
