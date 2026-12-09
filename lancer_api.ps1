# Lance l'API WORKREPÈRE en local uniquement (127.0.0.1:8000). Documentation : http://127.0.0.1:8000/docs
# Prérequis : MongoDB local démarré et base chargée (py run_pipeline.py). Arrêt : Ctrl+C.
Set-Location -Path $PSScriptRoot
py -m uvicorn api.main:app --host 127.0.0.1 --port 8000
