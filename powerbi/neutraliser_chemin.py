"""Filtre Git « clean » : neutralise le chemin local du paramètre Power Query DossierDonnees.

Le projet Power BI (PBIP/TMDL) contient un seul chemin propre au poste : la valeur du paramètre
`DossierDonnees` dans `expressions.tmdl`. Ce filtre la remplace par une valeur d'exemple au moment où Git
indexe le fichier ; le fichier de travail, utilisé par Power BI Desktop, n'est pas modifié.

Lit le fichier sur l'entrée standard, écrit la version neutralisée sur la sortie standard (octets inchangés
en dehors de la valeur). Échec explicite (code 1, rien sur la sortie) si le paramètre est présent sous une
forme non reconnue ou si un chemin personnel subsiste : avec `required = true`, Git refuse alors d'indexer.

Activation, une fois par clone (configuration locale non versionnée, interpréteur désigné par son chemin) :
    python -I powerbi/installer_filtre_git.py
Vérification du contenu réellement indexé, sans toucher à l'index du dépôt :
    python -I powerbi/verifier_chemin_indexe.py
Le fichier .gitattributes associe ce filtre aux fichiers expressions.tmdl du projet. Après un clone, saisir
le chemin réel de data/processed dans Power BI (Accueil > Transformer les données > Modifier les paramètres).
"""
import re
import sys

VALEUR_EXEMPLE = r"C:\chemin\vers\work-repere\data\processed"
MOTIF = re.compile(rb'^(expression DossierDonnees = )"[^"\r\n]*"', re.M)
DECLARATION = re.compile(rb"^expression\s+DossierDonnees\b", re.M)
# Chemins propres à un poste : dossier utilisateur Windows ou Unix, lecteur suivi d'un dossier, partage réseau.
CHEMIN_PERSONNEL = re.compile(rb"(?i)([A-Z]:[\\/]+(Users|Documents and Settings)[\\/]|/(home|Users)/[^/\s\"]+|\\\\[\w.-]+\\)")


class CheminNonNeutralise(ValueError):
    """Le contenu ne peut pas être indexé sans risque de publier un chemin du poste."""


def neutraliser(contenu: bytes) -> bytes:
    return MOTIF.sub(lambda m: m.group(1) + b'"' + VALEUR_EXEMPLE.encode("utf-8") + b'"', contenu)


def verifier(entree: bytes, sortie: bytes) -> None:
    declarations = len(DECLARATION.findall(entree))
    if declarations != len(MOTIF.findall(entree)):
        raise CheminNonNeutralise("paramètre DossierDonnees présent sous une forme non reconnue")
    if declarations > 1:
        raise CheminNonNeutralise("paramètre DossierDonnees déclaré plusieurs fois")
    trouve = CHEMIN_PERSONNEL.search(sortie)
    if trouve:
        raise CheminNonNeutralise("chemin propre au poste encore présent après neutralisation")


def filtrer(entree: bytes) -> bytes:
    sortie = neutraliser(entree)
    verifier(entree, sortie)
    return sortie


if __name__ == "__main__":
    try:
        resultat = filtrer(sys.stdin.buffer.read())
    except CheminNonNeutralise as erreur:
        sys.stderr.write(f"neutraliser_chemin : {erreur} ; indexation refusée.\n")   # chemin jamais affiché
        sys.exit(1)
    sys.stdout.buffer.write(resultat)
