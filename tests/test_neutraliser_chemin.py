"""Le filtre Git du projet Power BI retire le chemin local du paramètre DossierDonnees, et rien d'autre."""
import importlib.util
from pathlib import Path

CHEMIN = Path(__file__).resolve().parents[1] / "powerbi" / "neutraliser_chemin.py"
spec = importlib.util.spec_from_file_location("neutraliser_chemin", CHEMIN)
filtre = importlib.util.module_from_spec(spec)
spec.loader.exec_module(filtre)

TMDL = (b'expression DossierDonnees = "C:\\Users\\personne\\Documents\\projet\\data\\processed" meta '
        b'[IsParameterQuery=true, Type="Any", IsParameterQueryRequired=true]\r\n'
        b'\tlineageTag: ac7947af\r\n\r\n'
        b'expression OffresBrutes =\r\n\t\tlet\r\n\t\t    Source = Parquet.Document(File.Contents('
        b'DossierDonnees & "\\offres_clean.parquet"))\r\n')


def test_chemin_local_remplace_par_la_valeur_d_exemple():
    sortie = filtre.neutraliser(TMDL)
    assert b"Users" not in sortie and b"personne" not in sortie
    assert sortie.startswith(b'expression DossierDonnees = "C:\\chemin\\vers\\work-repere\\data\\processed" meta ')


def test_reste_du_fichier_inchange_octet_par_octet():
    sortie = filtre.neutraliser(TMDL)
    debut = TMDL.index(b" meta ")
    assert sortie[sortie.index(b" meta "):] == TMDL[debut:]                 # fins de ligne CRLF comprises


def test_fichier_sans_parametre_et_filtre_idempotent():
    autre = b"model Model\r\n\tculture: fr-FR\r\n"
    assert filtre.neutraliser(autre) == autre
    assert filtre.neutraliser(filtre.neutraliser(TMDL)) == filtre.neutraliser(TMDL)


def _executer(entree: bytes):
    import subprocess
    import sys
    return subprocess.run([sys.executable, "-I", str(CHEMIN)], input=entree, capture_output=True)


def test_filtre_refuse_un_parametre_sous_une_forme_non_reconnue():
    # Guillemets simples, espace en trop : neutraliser() ne remplacerait rien, le filtre doit échouer.
    for variante in (TMDL.replace(b'= "C:', b'=  "C:'), TMDL.replace(b"expression DossierDonnees =", b"expression DossierDonnees=")):
        try:
            filtre.filtrer(variante)
        except filtre.CheminNonNeutralise:
            continue
        raise AssertionError("variante non reconnue acceptée")


def test_filtre_refuse_un_chemin_personnel_restant_ailleurs_dans_le_fichier():
    autre = TMDL + b'expression Journal = "C:\\Users\\personne\\journal.csv"\r\n'
    try:
        filtre.filtrer(autre)
    except filtre.CheminNonNeutralise:
        return
    raise AssertionError("chemin personnel restant accepté")


def test_script_echoue_sans_sortie_et_sans_afficher_le_chemin():
    r = _executer(TMDL + b'x = "C:\\Users\\personne\\autre"\r\n')
    assert r.returncode == 1 and r.stdout == b""
    assert b"personne" not in r.stderr


def test_script_reussit_et_neutralise_le_fichier_valide():
    r = _executer(TMDL)
    assert r.returncode == 0 and r.stdout == filtre.neutraliser(TMDL)


def test_installation_designe_l_interpreteur_par_son_chemin_et_non_par_py():
    spec_i = importlib.util.spec_from_file_location("installer_filtre_git", CHEMIN.parent / "installer_filtre_git.py")
    installeur = importlib.util.module_from_spec(spec_i)
    spec_i.loader.exec_module(installeur)
    commande = installeur.commande_clean(r"C:\Program Files\Python314\python.exe")
    assert commande == '"C:/Program Files/Python314/python.exe" -I powerbi/neutraliser_chemin.py'
    assert not commande.startswith("py ")
