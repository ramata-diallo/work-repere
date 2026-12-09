# Valide le modèle sémantique TMDL avec le parseur de Microsoft livré avec Power BI Desktop (lecture seule).
# TmdlSerializer.DeserializeDatabaseFromFolder lit tout le dossier definition/ comme le fait Power BI à l'ouverture.
# Usage : powershell -ExecutionPolicy Bypass -File .\powerbi\valider_tmdl.ps1 [-Dossier <definition>]
# Code de sortie : 0 modèle valide ; 1 erreur TMDL (document, ligne, message) ; 2 parseur introuvable.
param(
    [string]$Dossier = (Join-Path $PSScriptRoot "projet\WORKREPERE.SemanticModel\definition"),
    [string]$CheminDll = $env:WR_TMDL_DLL   # facultatif : chemin de Microsoft.PowerBI.Tabular.dll si Get-AppxPackage échoue
)
$ErrorActionPreference = "Stop"
$paquet = if ($CheminDll) { $null } else { Get-AppxPackage -Name *PowerBIDesktop* -ErrorAction SilentlyContinue | Select-Object -First 1 }
$dll = if ($CheminDll) { $CheminDll } elseif ($paquet) { Join-Path $paquet.InstallLocation "bin\Microsoft.PowerBI.Tabular.dll" } else { $null }
if (-not $dll -or -not (Test-Path $dll)) {
    Write-Output "Parseur TMDL introuvable (Power BI Desktop, version Microsoft Store, non installé)."
    exit 2
}
$version = (Get-Item $dll).VersionInfo.FileVersion
Write-Output "Parseur : Microsoft.PowerBI.Tabular.dll $version"
Write-Output "Dossier : $(Split-Path -Leaf (Split-Path -Parent $Dossier))\definition"
try {
    Add-Type -Path $dll
} catch [System.Reflection.ReflectionTypeLoadException] {
    # Types annexes non chargeables : sans effet sur TmdlSerializer.
}
try {
    $base = [Microsoft.AnalysisServices.Tabular.TmdlSerializer]::DeserializeDatabaseFromFolder($Dossier)
} catch {
    $e = $_.Exception
    while ($e.InnerException -and -not ($e -is [Microsoft.AnalysisServices.Tabular.Tmdl.TmdlFormatException])) { $e = $e.InnerException }
    Write-Output "ERREUR TMDL : $($e.GetType().Name)"
    Write-Output $e.Message
    if ($e -is [Microsoft.AnalysisServices.Tabular.Tmdl.TmdlFormatException]) {
        Write-Output "Document : $($e.Document) ; ligne : $($e.Line)"
    }
    exit 1
}
$modele = $base.Model
$mesures = 0
foreach ($t in $modele.Tables) { $mesures += $t.Measures.Count }
Write-Output "Modèle valide : $($modele.Tables.Count) tables, $mesures mesures, $($modele.Relationships.Count) relations."
foreach ($t in $modele.Tables) {
    Write-Output ("  {0} : {1} colonnes, {2} mesures" -f $t.Name, $t.Columns.Count, $t.Measures.Count)
}
foreach ($t in $modele.Tables) { foreach ($m in $t.Measures) { if ($m.Name.Contains("'")) { Write-Output ("  Nom lu par le parseur : [{0}]" -f $m.Name) } } }
exit 0
