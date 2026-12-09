"""Lecture et adaptation de l'export La Bonne Alternance (tableau JSON d'objets, plusieurs centaines de Mo).

Le fichier est lu en flux, objet par objet : seuls les objets reconnus comme des offres sont gardés
en mémoire ; les recruteurs potentiels sont seulement comptés (ils restent dans le fichier brut).

Règles (validées, documentées dans docs/regles_nettoyage.md) :
- offre : identifier.partner_label différent de « recruteurs_lba », avec un type de contrat et une
  date d'expiration, comme le décrit la structure observée. Tout objet contradictoire ou sans
  partner_label est « ambigu » : écarté des offres et tracé, jamais classé en silence ;
- valeurs collectées : identifiants, titre, entreprise, sous-source, contrat détaillé, dates, statut,
  code ROME, niveau de diplôme, télétravail, lien de candidature ;
- valeurs extraites de l'adresse : code postal, ville, département (vide pour la Corse 20xxx, ambiguë) ;
- valeurs déduites : contrat « Alternance », statut à la date du fichier (lastUpdate du manifeste),
  région (référentiel BMO), libellé métier ROME (référentiel ROME, correspondance exacte du code) ;
- titre et entreprise : entités HTML décodées une seule fois (« &amp; » → « & »), décodages comptés ;
- description : HTML converti en texte, courriels et téléphones masqués et comptés ;
- annonces similaires : conservées et rattachées à un groupe (titre, entreprise, adresse renseignés).
"""
import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pandas as pd

SOURCE = "la_bonne_alternance"
LABEL_RECRUTEURS = "recruteurs_lba"
BLOC = 8 * 1024 * 1024

RE_COURRIEL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Un numéro collé à une lettre ou à un chiffre (identifiant technique « 6a0612345678b… ») n'est pas un téléphone :
# deux liens du 26/11/2026 étaient écartés à tort avec une version qui n'excluait que les chiffres voisins.
RE_TELEPHONE = re.compile(r"(?<![\w+])(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\w)")
MASQUE_COURRIEL = "[courriel masqué]"
MASQUE_TELEPHONE = "[téléphone masqué]"
PARAMETRES_SUIVI = re.compile(r"^(utm_|xtor$|at_|mtm_|pk_|gclid$|fbclid$)", re.I)


def objets_json(chemin, bloc=BLOC):
    """Produit chaque objet d'un tableau JSON de premier niveau sans charger le fichier entier."""
    decodeur = json.JSONDecoder()
    with open(chemin, "r", encoding="utf-8") as f:
        tampon, pos = f.read(bloc), 0
        while pos < len(tampon) and tampon[pos].isspace():
            pos += 1
        if pos >= len(tampon) or tampon[pos] != "[":
            raise ValueError(f"{Path(chemin).name} : le fichier ne commence pas par un tableau JSON.")
        pos += 1
        while True:
            while pos < len(tampon) and tampon[pos] in " \t\r\n,":
                pos += 1
            if pos >= len(tampon):
                suite = f.read(bloc)
                if not suite:
                    raise ValueError(f"{Path(chemin).name} : tableau JSON non terminé.")
                tampon, pos = suite, 0
                continue
            if tampon[pos] == "]":
                if (tampon[pos + 1:] + f.read()).strip():
                    raise ValueError(f"{Path(chemin).name} : contenu inattendu après la fin du tableau JSON.")
                return
            try:
                objet, fin = decodeur.raw_decode(tampon, pos)
            except json.JSONDecodeError:
                suite = f.read(bloc)
                if not suite:
                    raise ValueError(f"{Path(chemin).name} : objet JSON incomplet ou invalide.")
                tampon, pos = tampon[pos:] + suite, 0
                continue
            yield objet
            pos = fin
            if pos > bloc:
                tampon, pos = tampon[pos:], 0


def _get(objet, *cles):
    for cle in cles:
        if not isinstance(objet, dict):
            return None
        objet = objet.get(cle)
    return objet


def _texte(valeur):
    if valeur is None:
        return None
    texte = str(valeur).strip()
    return texte or None


def texte_decode(valeur):
    """Texte court (titre, entreprise) : entités HTML décodées une seule fois, sans retirer de balise.

    Un seul décodage : un double encodage (« &amp;amp; ») reste visible au lieu d'être deviné.
    Renvoie (texte, décodé ?) pour que chaque décodage soit compté.
    """
    texte = _texte(valeur)
    if texte is None:
        return None, False
    decode = _texte(html.unescape(texte))
    return decode, decode != texte


def classer(objet) -> tuple[str, str | None]:
    """Renvoie (« offre » | « recruteur » | « ambigu », motif de l'ambiguïté)."""
    label = _texte(_get(objet, "identifier", "partner_label"))
    types = _get(objet, "contract", "type") or []
    expiration = _texte(_get(objet, "offer", "publication", "expiration"))
    if label is None:
        return "ambigu", "partner_label absent"
    if label == LABEL_RECRUTEURS:
        if types or expiration:
            return "ambigu", "recruteur potentiel avec type de contrat ou date d'expiration"
        return "recruteur", None
    if not types:
        return "ambigu", "offre sans type de contrat"
    if expiration is None:
        return "ambigu", "offre sans date d'expiration"
    return "offre", None


def html_en_texte(valeur):
    """Retire les balises, décode les entités HTML et réduit les espaces."""
    if valeur is None:
        return None
    texte = re.sub(r"<\s*(br|/p|/li|/div|/h\d)\s*/?\s*>", "\n", str(valeur), flags=re.I)
    texte = html.unescape(re.sub(r"<[^>]+>", " ", texte))
    texte = re.sub(r"[ \t ]+", " ", texte)
    texte = re.sub(r"\s*\n\s*", "\n", texte).strip()
    return texte or None


def masquer_coordonnees(texte) -> tuple[str | None, int, int]:
    """Masque les courriels et téléphones détectés ; renvoie (texte, nb de courriels, nb de téléphones)."""
    if texte is None:
        return None, 0, 0
    texte, n_courriels = RE_COURRIEL.subn(MASQUE_COURRIEL, texte)
    texte, n_telephones = RE_TELEPHONE.subn(MASQUE_TELEPHONE, texte)
    return texte, n_courriels, n_telephones


def lire_adresse(adresse) -> tuple[str | None, str | None, str | None, str | None]:
    """(code postal, ville, département, motif) extraits de « 60610 Lacroix-Saint-Ouen » ou d'une adresse complète.

    Le dernier groupe de 5 chiffres est le code postal ; la ville est le texte qui le suit.
    Département : 3 caractères pour 97x/98x, vide pour la Corse (20xxx : 2A ou 2B, ambigu).
    """
    if not adresse:
        return None, None, None, "adresse absente"
    codes = list(re.finditer(r"\b(\d{5})\b", adresse))
    if not codes:
        return None, None, None, "adresse sans code postal"
    m = codes[-1]
    code_postal = m.group(1)
    ville = adresse[m.end():].strip(" ,-") or None
    if code_postal.startswith(("97", "98")):
        departement, motif = code_postal[:3], None
    elif code_postal.startswith("20"):
        departement, motif = None, "Corse : département 2A ou 2B non déductible du code postal"
    else:
        departement, motif = code_postal[:2], None
    return code_postal, ville, departement, motif


def controler_url(url) -> tuple[str | None, str | None, bool]:
    """(url conservée ou None, motif de rejet, présence de paramètres de suivi). Aucune requête réseau."""
    url = _texte(url)
    if url is None:
        return None, "lien absent", False
    parties = urlsplit(url)
    if parties.scheme not in ("http", "https") or not parties.netloc or re.search(r"\s", url):
        return None, "format de lien invalide", False
    if RE_COURRIEL.search(url) or RE_TELEPHONE.search(url):
        return None, "coordonnées personnelles dans le lien", False
    noms = [nom for nom, _ in parse_qsl(parties.query, keep_blank_values=True)]
    noms += [nom for nom, _ in parse_qsl(parties.fragment.split("#")[-1], keep_blank_values=True)]
    return url, None, any(PARAMETRES_SUIVI.match(nom) for nom in noms)


def statut_a_la_date(statut, creation, expiration, reference) -> bool | None:
    """Vrai si l'offre est « Active » et que la date de référence est dans [création, expiration].

    Indisponible (None) si le statut, une date ou la référence manque, est illisible ou incohérente.
    Ce n'est pas un statut en temps réel : il vaut à la date du fichier (lastUpdate du manifeste).
    """
    debut = pd.to_datetime(creation, errors="coerce", utc=True)
    fin = pd.to_datetime(expiration, errors="coerce", utc=True)
    if statut is None or reference is None or pd.isna(debut) or pd.isna(fin) or fin < debut:
        return None
    if statut != "Active":
        return False
    return bool(debut <= reference <= fin)


def lire_export(chemin, date_reference, correspondance_bmo=None, referentiel_rome=None, bloc=BLOC):
    """Lit l'export et renvoie (offres adaptées, objets ambigus, compteurs)."""
    reference = pd.Timestamp(date_reference)
    reference = reference.tz_localize("UTC") if reference.tzinfo is None else reference.tz_convert("UTC")
    lignes, ambigus, compteurs = [], [], Counter()
    for objet in objets_json(chemin, bloc=bloc):
        compteurs["objets_lus"] += 1
        classe, motif = classer(objet)
        compteurs[classe] += 1
        if classe == "recruteur":
            continue
        if classe == "ambigu":
            ambigus.append({"id_source": _texte(_get(objet, "identifier", "id")),
                            "partner_label": _texte(_get(objet, "identifier", "partner_label")), "motif": motif})
            continue
        adresse = _texte(_get(objet, "workplace", "location", "address"))
        code_postal, ville, departement, motif_geo = lire_adresse(adresse)
        if motif_geo:
            compteurs["geo : " + motif_geo] += 1
        description, n_courriels, n_telephones = masquer_coordonnees(html_en_texte(_get(objet, "offer", "description")))
        compteurs["courriels masqués"] += n_courriels
        compteurs["téléphones masqués"] += n_telephones
        compteurs["offres avec coordonnées masquées"] += bool(n_courriels or n_telephones)
        url, motif_url, suivi = controler_url(_get(objet, "apply", "url"))
        if motif_url:
            compteurs["lien écarté : " + motif_url] += 1
        compteurs["liens avec paramètres de suivi"] += suivi
        codes_rome = [c for c in (_get(objet, "offer", "rome_codes") or []) if _texte(c)]
        compteurs[f"offres avec {min(len(codes_rome), 2)}{'+' if len(codes_rome) > 1 else ''} code(s) ROME"] += 1
        titre, titre_decode = texte_decode(_get(objet, "offer", "title"))
        entreprise, entreprise_decode = texte_decode(_get(objet, "workplace", "name"))
        compteurs["titres : entités HTML décodées"] += titre_decode
        compteurs["entreprises : entités HTML décodées"] += entreprise_decode
        diplome = _get(objet, "offer", "target_diploma")
        statut = _texte(_get(objet, "offer", "status"))
        creation = _texte(_get(objet, "offer", "publication", "creation"))
        expiration = _texte(_get(objet, "offer", "publication", "expiration"))
        lignes.append({
            "id_source": _texte(_get(objet, "identifier", "id")),
            "id_partenaire": _texte(_get(objet, "identifier", "partner_job_id")),
            "sous_source": _texte(_get(objet, "identifier", "partner_label")),
            "titre": titre,
            "entreprise": entreprise,
            "code_postal": code_postal, "ville": ville, "departement": departement,
            "contrat": "Alternance",
            "contrat_detail": " + ".join(sorted(_get(objet, "contract", "type"))),
            "date_publication": creation,
            "date_fin_publication": expiration,
            "statut_offre": statut,
            "offre_active_au_fichier": statut_a_la_date(statut, creation, expiration, reference),
            "code_rome": codes_rome[0] if len(codes_rome) == 1 else (" ; ".join(codes_rome) or None),
            "niveau_diplome": _texte(diplome.get("label")) if isinstance(diplome, dict) else None,
            "teletravail": _texte(_get(objet, "contract", "remote")),
            "url_offre": url,
            "description": description,
            "nb_coordonnees_masquees": n_courriels + n_telephones,
            "_cle_similarite": _cle_similarite(titre, entreprise, adresse),
        })
    df = pd.DataFrame(lignes)
    if df.empty:
        return df, pd.DataFrame(ambigus, columns=["id_source", "partner_label", "motif"]), compteurs
    df = ajouter_groupes_similaires(df)
    df["region"] = deduire_region(df, correspondance_bmo)
    df["metier_rome"] = enrichir_rome(df["code_rome"], referentiel_rome)
    for champ in df.columns:
        if df[champ].dtype == object and champ not in ("offre_active_au_fichier",):
            df[champ] = df[champ].astype("string")
    df["offre_active_au_fichier"] = df["offre_active_au_fichier"].astype("boolean")
    df["nb_coordonnees_masquees"] = df["nb_coordonnees_masquees"].astype("int64")
    return df, pd.DataFrame(ambigus, columns=["id_source", "partner_label", "motif"]), compteurs


def _normaliser(valeur):
    texte = _texte(valeur)
    return re.sub(r"\s+", " ", texte.lower()) if texte else None


def _cle_similarite(titre, entreprise, adresse):
    """Clé titre | entreprise | adresse, seulement si les trois sont renseignés (pas de regroupement sur du vide)."""
    morceaux = [_normaliser(titre), _normaliser(entreprise), _normaliser(adresse)]
    return None if None in morceaux else hashlib.sha1("|".join(morceaux).encode("utf-8")).hexdigest()[:16]


def ajouter_groupes_similaires(df: pd.DataFrame) -> pd.DataFrame:
    """Rattache les annonces similaires (même clé, au moins deux annonces) à un groupe, sans en supprimer.

    similarite_description : « identiques », « différentes » ou « indisponibles » (une description manque) ;
    similarite_partenaires : « même sous-source » ou « plusieurs partenaires ».
    """
    cle = df.pop("_cle_similarite")
    taille = cle.map(cle.value_counts()).where(cle.notna())
    dans_groupe = taille.ge(2).fillna(False).astype(bool)
    df["groupe_similaire"] = ("lba-sim-" + cle).where(dans_groupe)
    df["similarite_description"] = None
    df["similarite_partenaires"] = None
    texte = df["description"].fillna("").str.lower().str.replace(r"\W+", " ", regex=True).str.strip()
    for valeur, lignes in df[dans_groupe].groupby(cle[dans_groupe]).groups.items():
        descriptions = df.loc[lignes, "description"]
        if descriptions.isna().any():
            nature = "indisponibles"
        else:
            nature = "identiques" if texte.loc[lignes].nunique() == 1 else "différentes"
        df.loc[lignes, "similarite_description"] = nature
        df.loc[lignes, "similarite_partenaires"] = ("même sous-source" if df.loc[lignes, "sous_source"].nunique() == 1
                                                     else "plusieurs partenaires")
    return df


def deduire_region(df: pd.DataFrame, correspondance_bmo) -> pd.Series:
    """Région BMO du département ; pour la Corse (département vide, code postal 20xxx), la région n'est
    déduite que si 2A et 2B mènent à la même région dans le référentiel."""
    if correspondance_bmo is None:
        return pd.Series(pd.NA, index=df.index, dtype="string")
    region = df["departement"].map(correspondance_bmo).astype("string")
    regions_corse = {correspondance_bmo.get(code) for code in ("2A", "2B")}
    if len(regions_corse) == 1 and None not in regions_corse:
        corse = df["departement"].isna() & df["code_postal"].fillna("").str.startswith("20")
        region = region.mask(corse, regions_corse.pop())
    return region


def enrichir_rome(codes: pd.Series, referentiel) -> pd.Series:
    """Libellé de fiche ROME pour une correspondance exacte d'un code unique ; sinon vide."""
    if referentiel is None:
        return pd.Series(pd.NA, index=codes.index, dtype="string")
    return codes.map(lambda c: referentiel.get(c) if isinstance(c, str) and ";" not in c else None).astype("string")


def lire_manifeste(dossier: Path) -> dict:
    return json.loads((dossier / "manifeste_collecte.json").read_text(encoding="utf-8"))
