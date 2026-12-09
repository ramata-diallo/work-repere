<#
Exporte la table « Controle » du modèle Power BI ouvert, en lecture seule, vers un CSV « indicateur;dimension;valeur »
attendu par notebooks/controle_concordance_powerbi.py.

Prérequis : le projet powerbi/projet/WORKREPERE.pbip est ouvert dans Power BI Desktop et actualisé.
Méthode : bibliothèque cliente fournie avec Power BI Desktop (Microsoft.PowerBI.AdomdClient.dll), connexion au moteur
Analysis Services local de Power BI (port lu dans msmdsrv.port.txt), requête DAX « EVALUATE Controle ». Aucune écriture
dans le modèle.

Usage, depuis le dossier du projet :
    powershell -ExecutionPolicy Bypass -File .\notebooks\exporter_controle_powerbi.ps1 [-Sortie chemin.csv] [-Port 12345]
puis :
    py -I notebooks\controle_concordance_powerbi.py <chemin.csv>
#>
param(
    [string]$Sortie = (Join-Path $PSScriptRoot "..\data\processed\controle_powerbi.csv"),
    [int]$Port = 0
)
$ErrorActionPreference = "Stop"

$paquet = Get-AppxPackage -Name Microsoft.MicrosoftPowerBIDesktop -ErrorAction SilentlyContinue
$dll = if ($paquet) { Join-Path $paquet.InstallLocation "bin\Microsoft.PowerBI.AdomdClient.dll" } else { $null }
if (-not $dll -or -not (Test-Path $dll)) { Write-Output "Power BI Desktop (Microsoft Store) introuvable : bibliothèque cliente absente."; exit 1 }
[System.Reflection.Assembly]::LoadFrom($dll) | Out-Null

if ($Port -eq 0) {
    $racines = @("$env:USERPROFILE\Microsoft\Power BI Desktop Store App", "$env:LOCALAPPDATA\Microsoft\Power BI Desktop Store App",
                 "$env:LOCALAPPDATA\Microsoft\Power BI Desktop") | Where-Object { Test-Path $_ }
    $fichiers = @($racines | ForEach-Object { Get-ChildItem -Path $_ -Recurse -Filter msmdsrv.port.txt -ErrorAction SilentlyContinue })
    if ($fichiers.Count -eq 0) { Write-Output "Aucun modèle Power BI ouvert : ouvrir WORKREPERE.pbip puis relancer."; exit 1 }
    if ($fichiers.Count -gt 1) {
        Write-Output "Plusieurs fenêtres Power BI ouvertes ($($fichiers.Count)) : fermer les autres ou préciser -Port."
        $fichiers | ForEach-Object { Write-Output ("  port " + (Get-Content $_.FullName -Encoding Unicode).Trim()) }
        exit 1
    }
    $Port = [int](Get-Content $fichiers[0].FullName -Encoding Unicode).Trim()
}

$connexion = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port")
$connexion.Open()
try {
    $commande = $connexion.CreateCommand()
    $commande.CommandText = "EVALUATE Controle"
    $lecteur = $commande.ExecuteReader()
    $lignes = New-Object System.Collections.Generic.List[string]
    $lignes.Add("indicateur;dimension;valeur")
    while ($lecteur.Read()) {
        $ind = [string]$lecteur.GetValue(0); $dim = [string]$lecteur.GetValue(1); $val = $lecteur.GetValue(2)
        if ($ind.Contains(";") -or $dim.Contains(";")) { Write-Output "Point-virgule dans une valeur : $ind / $dim"; exit 1 }
        $lignes.Add("$ind;$dim;$val")
    }
    $lecteur.Close()
} finally { $connexion.Close() }

$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines([System.IO.Path]::GetFullPath($Sortie), $lignes, $utf8)
Write-Output ("Export écrit : {0} ({1} indicateurs, port {2})" -f $Sortie, ($lignes.Count - 1), $Port)
