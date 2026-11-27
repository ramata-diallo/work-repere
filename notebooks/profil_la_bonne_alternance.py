"""Profil en lecture seule de l'export La Bonne Alternance (tableau JSON d'objets).

Lecture en flux (décodage objet par objet avec json.JSONDecoder.raw_decode) : le fichier n'est jamais
chargé entièrement en mémoire et n'est jamais modifié. Aucune dépendance hors bibliothèque standard,
sauf l'extracteur de compétences du projet (src/competences.py), utilisé en lecture.

Usage, depuis le dossier du projet :
    py -I notebooks\\profil_la_bonne_alternance.py <export_offres.json> <rapport.json> [tous|offres|recruteurs]
Le périmètre « offres » exclut les recruteurs potentiels (partner_label = recruteurs_lba), qui ne sont pas des offres.
Le rapport JSON est écrit à l'emplacement indiqué (prévu : data/processed/, exclu de Git) ;
un résumé lisible s'affiche dans le terminal.
"""
import hashlib
import html
import json
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from competences import competences_offre  # noqa: E402

BLOC = 8 * 1024 * 1024
MAX_DISTINCTS = 50_000          # au-delà, le nombre de valeurs distinctes est signalé comme « au moins »
LONGUEUR_MAX_DISTINCT = 300     # les textes longs (descriptions) ne sont pas comptés en valeurs distinctes


def objets(chemin):
    """Produit chaque objet du tableau JSON de premier niveau, sans charger le fichier entier."""
    dec = json.JSONDecoder()
    with open(chemin, "r", encoding="utf-8") as f:
        tampon, pos, debut = f.read(BLOC), 0, True
        while True:
            while pos < len(tampon) and tampon[pos] in " \t\r\n,":
                pos += 1
            if debut:
                if tampon[pos] != "[":
                    raise ValueError("Le fichier ne commence pas par un tableau JSON.")
                pos, debut = pos + 1, False
                continue
            if pos < len(tampon) and tampon[pos] == "]":
                reste = tampon[pos + 1:].strip() + f.read().strip()
                if reste:
                    raise ValueError("Contenu après la fin du tableau JSON.")
                return
            try:
                obj, fin = dec.raw_decode(tampon, pos)
            except json.JSONDecodeError:
                suite = f.read(BLOC)
                if not suite:
                    raise ValueError(f"JSON incomplet ou invalide vers la position {pos} du dernier bloc.")
                tampon, pos = tampon[pos:] + suite, 0
                continue
            yield obj
            pos = fin
            if pos > BLOC:
                tampon, pos = tampon[pos:], 0


def feuilles(obj, prefixe=""):
    """Chemins des valeurs : les listes sont notées [] ; une liste vide est une feuille vide."""
    if isinstance(obj, dict):
        if not obj:
            yield prefixe, {}
        for k, v in obj.items():
            yield from feuilles(v, f"{prefixe}.{k}" if prefixe else k)
    elif isinstance(obj, list):
        if not obj:
            yield prefixe + "[]", None
        elif all(not isinstance(x, (dict, list)) for x in obj):
            yield prefixe + "[]", obj
        else:
            for x in obj:
                yield from feuilles(x, prefixe + "[]")
    else:
        yield prefixe, obj


def vide(v):
    return v is None or v == "" or v == [] or v == {}


def get(o, *cles):
    for c in cles:
        if not isinstance(o, dict):
            return None
        o = o.get(c)
    return o


def lire_date(texte):
    if not isinstance(texte, str) or not texte:
        return None
    try:
        return datetime.fromisoformat(texte.replace("Z", "+00:00"))
    except ValueError:
        return "illisible"


def texte_brut(h):
    return html.unescape(re.sub(r"<[^>]+>", " ", h or ""))


RE_CP = re.compile(r"\b(\d{5})\b")
RE_TEL = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)")
RE_MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
RE_EURO = re.compile(r"\d[\d\s .,]*\s?(?:€|euros?\b)", re.I)


def departement(cp):
    if cp.startswith("97") or cp.startswith("98"):
        return cp[:3]
    if cp.startswith("20"):
        return "2A/2B"      # la Corse ne se déduit pas du seul code postal
    return cp[:2]


def main(chemin, sortie, perimetre="tous"):
    t0 = time.perf_counter()
    n = lus = 0
    formes_adresse = Counter()
    presence, nonvide, types = Counter(), Counter(), defaultdict(Counter)
    distincts = defaultdict(set)
    sature = set()
    exemples = defaultdict(list)
    ids, ids_doublons = set(), Counter()
    partner_ids, partner_ids_doublons = set(), 0
    empreintes_completes, doublons_exacts = set(), 0
    cle_contenu = Counter()
    cle_contenu_partenaires = defaultdict(set)
    par_label, statut_par_label = Counter(), defaultdict(Counter)
    types_contrat, duree = Counter(), Counter()
    rome_par_offre, rome_codes, rome_domaines = Counter(), Counter(), Counter()
    cp_trouve, sans_cp, deps, geopoint = 0, 0, Counter(), 0
    dates = {"creation": Counter(), "expiration": Counter()}
    bornes = {"creation": [None, None], "expiration": [None, None]}
    exp_avant_creation, exp_avant_maj = 0, 0
    url_presente, url_domaines, url_non_http = 0, Counter(), 0
    tel_champ, tel_desc, mail_desc, euro_desc = 0, 0, 0, 0
    comp_offres, comp_compteur, desc_presentes = 0, Counter(), 0
    delegue = Counter()
    manifeste = Path(chemin).parent / "manifeste_collecte.json"
    maj = (datetime.fromisoformat(json.loads(manifeste.read_text(encoding="utf-8"))["lastUpdate"].replace("Z", "+00:00"))
           if manifeste.is_file() else None)

    for o in objets(chemin):
        lus += 1
        recruteur = get(o, "identifier", "partner_label") == "recruteurs_lba"
        if (perimetre == "offres" and recruteur) or (perimetre == "recruteurs" and not recruteur):
            continue
        n += 1
        brut = json.dumps(o, sort_keys=True, ensure_ascii=False).encode("utf-8")
        h = hashlib.sha1(brut).digest()
        if h in empreintes_completes:
            doublons_exacts += 1
        empreintes_completes.add(h)

        for chemin_f, v in feuilles(o):
            presence[chemin_f] += 1
            types[chemin_f][type(v).__name__] += 1
            if not vide(v):
                nonvide[chemin_f] += 1
                vals = v if isinstance(v, list) else [v]
                for x in vals:
                    s = str(x)
                    if len(s) <= LONGUEUR_MAX_DISTINCT and chemin_f not in sature:
                        distincts[chemin_f].add(s)
                        if len(distincts[chemin_f]) >= MAX_DISTINCTS:
                            sature.add(chemin_f)
                    if len(exemples[chemin_f]) < 3 and s not in exemples[chemin_f]:
                        exemples[chemin_f].append(s[:120])

        label = get(o, "identifier", "partner_label") or "(vide)"
        par_label[label] += 1
        statut_par_label[label][str(get(o, "offer", "status"))] += 1
        ident = get(o, "identifier", "id")
        if ident in ids:
            ids_doublons[label] += 1
        ids.add(ident)
        pj = (label, get(o, "identifier", "partner_job_id"))
        if pj[1] is not None:
            if pj in partner_ids:
                partner_ids_doublons += 1
            partner_ids.add(pj)

        titre = (get(o, "offer", "title") or "").strip().lower()
        entreprise = (get(o, "workplace", "name") or "").strip().lower()
        adresse = (get(o, "workplace", "location", "address") or "").strip().lower()
        if titre and entreprise:
            k = hashlib.sha1(f"{titre}|{entreprise}|{adresse}".encode()).digest()
            cle_contenu[k] += 1
            cle_contenu_partenaires[k].add(label)

        types_contrat[" + ".join(sorted(get(o, "contract", "type") or [])) or "(vide)"] += 1
        duree[str(get(o, "contract", "duration"))] += 1

        romes = get(o, "offer", "rome_codes") or []
        rome_par_offre[len(romes)] += 1
        for r in romes:
            rome_codes[r] += 1
            rome_domaines[r[:1]] += 1

        forme = ("vide" if not adresse else "code postal + ville" if re.fullmatch(r"\d{5} [^\d]+", adresse)
                 else "contient un code postal" if RE_CP.search(adresse) else "sans code postal")
        formes_adresse[forme] += 1
        m = RE_CP.search(adresse)
        if m:
            cp_trouve += 1
            deps[departement(m.group(1))] += 1
        else:
            sans_cp += 1
        if get(o, "workplace", "location", "geopoint", "coordinates"):
            geopoint += 1

        for cle in ("creation", "expiration"):
            d = lire_date(get(o, "offer", "publication", cle))
            if d is None:
                dates[cle]["absente"] += 1
            elif d == "illisible":
                dates[cle]["illisible"] += 1
            else:
                dates[cle]["lisible"] += 1
                b = bornes[cle]
                b[0] = d if b[0] is None or d < b[0] else b[0]
                b[1] = d if b[1] is None or d > b[1] else b[1]
        c = lire_date(get(o, "offer", "publication", "creation"))
        e = lire_date(get(o, "offer", "publication", "expiration"))
        if isinstance(c, datetime) and isinstance(e, datetime) and e < c:
            exp_avant_creation += 1
        if maj is not None and isinstance(e, datetime) and e < maj:
            exp_avant_maj += 1

        url = get(o, "apply", "url")
        if url:
            url_presente += 1
            p = urlsplit(url)
            if p.scheme not in ("http", "https"):
                url_non_http += 1
            url_domaines[p.netloc.lower()] += 1
        if get(o, "apply", "phone"):
            tel_champ += 1
        desc = get(o, "offer", "description")
        if desc:
            desc_presentes += 1
            t = texte_brut(desc)
            tel_desc += bool(RE_TEL.search(t))
            mail_desc += bool(RE_MAIL.search(t))
            euro_desc += bool(RE_EURO.search(t))
            comps = competences_offre(t)
            if comps:
                comp_offres += 1
                comp_compteur.update(comps)
        delegue[str(o.get("is_delegated"))] += 1

    rapport = {
        "fichier": str(Path(chemin).name), "perimetre": perimetre, "objets_lus": lus, "objets": n, "duree_s": round(time.perf_counter() - t0, 1),
        "objets_identiques_octet_pres": doublons_exacts,
        "identifier.id_distincts": len(ids), "identifier.id_repetes_par_label": dict(ids_doublons),
        "partner_job_id_repetes_meme_label": partner_ids_doublons,
        "meme_titre_entreprise_adresse": {
            "groupes_de_2_ou_plus": sum(1 for v in cle_contenu.values() if v > 1),
            "offres_en_surplus": sum(v - 1 for v in cle_contenu.values() if v > 1),
            "groupes_multi_partenaires": sum(1 for k, v in cle_contenu.items() if v > 1 and len(cle_contenu_partenaires[k]) > 1),
        },
        "partner_label": dict(par_label.most_common()),
        "statut_par_partner_label": {k: dict(v) for k, v in statut_par_label.items()},
        "contract.type": dict(types_contrat.most_common()),
        "contract.duration_top": dict(duree.most_common(15)),
        "rome_codes_par_offre": dict(sorted(rome_par_offre.items())),
        "rome_codes_distincts": len(rome_codes), "rome_top20": dict(rome_codes.most_common(20)),
        "rome_domaines": dict(rome_domaines.most_common()),
        "geographie": {"formes_adresse": dict(formes_adresse), "code_postal_extrait": cp_trouve, "sans_code_postal": sans_cp,
                       "geopoint_present": geopoint, "departements_distincts": len(deps),
                       "departements_top20": dict(deps.most_common(20)),
                       "departements_97x_98x": {k: v for k, v in deps.items() if len(k) == 3}},
        "dates": {k: dict(v) for k, v in dates.items()},
        "bornes_dates": {k: [str(b[0]), str(b[1])] for k, b in bornes.items()},
        "expiration_avant_creation": exp_avant_creation,
        "expiration_avant_lastUpdate": exp_avant_maj if maj is not None else "indisponible (pas de manifeste)",
        "liens": {"apply.url_presente": url_presente, "non_http": url_non_http,
                  "domaines_top15": dict(url_domaines.most_common(15)), "domaines_distincts": len(url_domaines)},
        "donnees_personnelles": {"apply.phone_renseigne": tel_champ,
                                 "description_avec_telephone": tel_desc,
                                 "description_avec_email": mail_desc},
        "salaire": {"description_avec_montant_euros": euro_desc},
        "competences_dictionnaire_projet": {"descriptions": desc_presentes, "offres_avec_competence": comp_offres,
                                            "top15": dict(comp_compteur.most_common(15))},
        "is_delegated": dict(delegue),
        "champs": {c: {"present": presence[c], "non_vide": nonvide[c], "types": dict(types[c]),
                       "distincts": (f">= {MAX_DISTINCTS}" if c in sature else len(distincts[c])),
                       "exemples": exemples[c]} for c in sorted(presence)},
    }
    Path(sortie).write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding="utf-8")
    resume = {k: v for k, v in rapport.items() if k != "champs"}
    print(json.dumps(resume, ensure_ascii=False, indent=1))
    print("\nComplétude par champ (non vide / objets) :")
    for c, d in rapport["champs"].items():
        print(f"  {c:55s} {d['non_vide']:>8} / {n}  distincts={d['distincts']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "tous")
