"""Crée une copie anonymisée d'une sortie de terminal, publiable, et prouve que rien d'autre n'a changé.

Usage (depuis le dossier du projet) :
    py -I notebooks\\anonymiser_sortie.py <fichier original> <fichier anonymisé>

Remplacements :
- le chemin du dossier du projet (ex. C:\\Users\\<nom>\\Downloads\\work-repere\\work-repere) -> <DOSSIER_PROJET> ;
- tout autre chemin d'utilisateur Windows (C:\\Users\\<nom>) -> C:\\Users\\<UTILISATEUR>.
Les adresses IP et e-mail ne sont pas remplacées automatiquement : leur présence arrête le script,
pour qu'elles soient examinées avant toute publication.

Contrôles affichés : nombre de lignes identique ; toutes les lignes non concernées identiques
octet pour octet ; tous les nombres de chaque ligne identiques avant et après.
"""
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
original, sortie = Path(sys.argv[1]), Path(sys.argv[2])
texte = original.read_text(encoding="utf-8-sig")

DOSSIER_PROJET = re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+\\Downloads\\work-repere\\work-repere")
UTILISATEUR = re.compile(r"([A-Za-z]:\\Users\\)[^\\\s]+")
IP = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}")

trouves = IP.findall(texte) + EMAIL.findall(texte)
if trouves:
    sys.exit(f"Arrêt : adresse IP ou e-mail présente ({len(trouves)}), à examiner avant publication.")

lignes_avant = texte.splitlines()
lignes_apres = [UTILISATEUR.sub(r"\1<UTILISATEUR>", DOSSIER_PROJET.sub("<DOSSIER_PROJET>", ligne))
                for ligne in lignes_avant]
sortie.write_text("\n".join(lignes_apres) + "\n", encoding="utf-8")

modifiees = [i + 1 for i, (a, b) in enumerate(zip(lignes_avant, lignes_apres)) if a != b]
nombres_identiques = all(re.findall(r"\d+(?:[.,]\d+)?", UTILISATEUR.sub("", DOSSIER_PROJET.sub("", a)))
                         == re.findall(r"\d+(?:[.,]\d+)?", b.replace("<DOSSIER_PROJET>", "").replace("<UTILISATEUR>", ""))
                         for a, b in zip(lignes_avant, lignes_apres))
print(f"Lignes : {len(lignes_avant)} avant, {len(lignes_apres)} après")
print(f"Lignes modifiées : {len(modifiees)} -> {modifiees}")
print(f"Lignes non modifiées identiques : {sum(a == b for a, b in zip(lignes_avant, lignes_apres))} / {len(lignes_avant)}")
print(f"Nombres de chaque ligne inchangés (hors chemins) : {nombres_identiques}")
print(f"Reste-t-il un nom d'utilisateur ? {bool(re.search(r'Users\\\\(?!<UTILISATEUR>)', sortie.read_text(encoding='utf-8')))}")
for i in modifiees:
    print(f"  ligne {i} : {lignes_apres[i - 1]}")
