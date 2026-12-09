"""Bloc 3 en TMDL (Power BI fermé, projet sauvegardé) : colonnes de qualité des dates, calendrier protégé,
unicité offre–compétence, mesures DAX et table de contrôle. UTF-8 sans BOM, fins de ligne CRLF.

Script ponctuel conservé comme preuve de génération : il modifie une seule fois les fichiers du projet (chaque
remplacement vérifie que le texte attendu est présent une seule fois ; une seconde exécution s'arrête donc sans rien
écrire). Les noms d'objets sont écrits par powerbi/tmdl_noms.nom_tmdl (apostrophes internes doublées).

Usage : py -I notebooks/bloc3_tmdl.py <dossier powerbi/projet>
"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "powerbi"))
from tmdl_noms import nom_tmdl  # noqa: E402

def lire(p):
    return p.read_bytes().decode("utf-8").replace("\r\n", "\n")


def ecrire(p, texte):
    p.write_bytes(texte.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


def tag():
    return str(uuid.uuid4())


def remplacer(texte, ancien, nouveau):
    assert texte.count(ancien) == 1, ancien[:80]
    return texte.replace(ancien, nouveau)


colonnes = f'''	/// Date de collecte du fichier de la source (déduite du nom du fichier) : CSP 22/11/2026, Région 24/11/2026, LBA 27/11/2026.
	column date_reference_collecte
		dataType: dateTime
		formatString: Short Date
		lineageTag: {tag()}
		summarizeBy: none
		sourceColumn: date_reference_collecte

		annotation SummarizationSetBy = Automatic

		annotation UnderlyingDateTimeDataType = Date

	/// Qualité de la date de publication : renseignée, absente, ou postérieure à la collecte (date de la source conservée, signalée).
	column qualite_date_publication
		dataType: string
		lineageTag: {tag()}
		summarizeBy: none
		sourceColumn: qualite_date_publication

		annotation SummarizationSetBy = Automatic

	/// Vrai si le mois de publication est celui de la collecte ou un mois postérieur : effectifs du mois incomplets. Vide si la date manque.
	column periode_incomplete
		dataType: boolean
		formatString: """TRUE"";""TRUE"";""FALSE"""
		lineageTag: {tag()}
		summarizeBy: none
		sourceColumn: periode_incomplete

		annotation SummarizationSetBy = Automatic

'''

# ── Mesures (hébergées dans la table de faits) ──────────────────────────────────────────────────────────
MESURES = [
    # (dossier, nom, expression, format, description)
    ("1. Volumes", "Offres (nombre)", "COUNTROWS ( Offres )", "#,0",
     "Offres collectées dans le contexte de filtre (une ligne par offre)."),
    ("1. Volumes", "Annonces distinctes après regroupement",
     "CALCULATE ( [Offres (nombre)], ISBLANK ( Offres[groupe_similaire] ) ) + CALCULATE ( DISTINCTCOUNTNOBLANK ( Offres[groupe_similaire] ) )",
     "#,0", "Annonces hors groupe + une par groupe d'annonces similaires (La Bonne Alternance)."),
    ("1. Volumes", "Employeurs distincts", "DISTINCTCOUNTNOBLANK ( Offres[entreprise] )", "#,0",
     "Noms d'employeurs distincts tels qu'écrits par la source (pas de rapprochement SIREN)."),
    ("2. Statut", "Offres au statut connu", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[offre_active_au_fichier] ), NOT ISBLANK ( Offres[offre_active_au_fichier] ) ) ) )", "#,0",
     "Offres dont le statut à la date de référence de la source est connu (Région Île-de-France : aucun)."),
    ("2. Statut", "Offres actives à la date de référence", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[offre_active_au_fichier] ), Offres[offre_active_au_fichier] == TRUE () ) ) )", "#,0",
     "Actives à la date de référence de leur source, pas aujourd'hui. Égalité stricte (==) : un statut vide n'est jamais compté."),
    ("2. Statut", "Offres hors période à la date de référence", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[offre_active_au_fichier] ), Offres[offre_active_au_fichier] == FALSE () ) ) )", "#,0",
     "Hors période de publication à la date de référence de leur source : fin passée (277 422 au 22/11/2026) ou début à venir (37). Égalité stricte (==) : en DAX, BLANK = FALSE () est vrai, ce qui comptait aussi les statuts inconnus."),
    ("2. Statut", "Offres au statut inconnu", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[offre_active_au_fichier] ), ISBLANK ( Offres[offre_active_au_fichier] ) ) ) )", "#,0",
     "Statut indisponible : à afficher séparément. Actives + hors période + inconnues = total, dans tout contexte de filtre."),
    ("2. Statut", "Taux d'offres actives", "DIVIDE ( [Offres actives à la date de référence], [Offres au statut connu] )", "0.0 %",
     "Dénominateur : offres au statut connu."),
    ("2. Statut", "Couverture du statut", "DIVIDE ( [Offres au statut connu], [Offres (nombre)] )", "0.0 %",
     "Part des offres dont le statut est connu."),
    ("3. Territoires", "Offres à la région connue", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[region] ), NOT ISBLANK ( Offres[region] ) ) ) )", "#,0",
     "Offres dont la région est renseignée ou déduite."),
    ("3. Territoires", "Part de la région",
     "DIVIDE ( [Offres à la région connue], CALCULATE ( [Offres à la région connue], REMOVEFILTERS ( Geographie ) ) )", "0.0 %",
     "Numérateur et dénominateur : offres à la région connue (la ligne « Non renseignée » n'a pas de part ; ses offres sont comptées à part). Filtres de géographie (région, département) retirés du dénominateur ; source, statut et période conservés."),
    ("3. Territoires", "Couverture géographique", "DIVIDE ( [Offres à la région connue], [Offres (nombre)] )", "0.0 %",
     "Part des offres dont la région est connue."),
    ("4. Contrats", "Offres au contrat connu", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[contrat] ), NOT ISBLANK ( Offres[contrat] ) ) ) )", "#,0",
     "Couverture très inégale : CSP 8 %, LBA 100 %, Région 3,5 %."),
    ("4. Contrats", "Part du contrat",
     "DIVIDE ( [Offres au contrat connu], CALCULATE ( [Offres au contrat connu], REMOVEFILTERS ( Offres[contrat], Offres[contrat_affichage] ) ) )", "0.0 %",
     "Numérateur et dénominateur : offres au contrat connu (« Non renseigné » sans part)."),
    ("4. Contrats", "Couverture du contrat", "DIVIDE ( [Offres au contrat connu], [Offres (nombre)] )", "0.0 %",
     "Part des offres dont le contrat est connu."),
    ("5. Métiers", "Offres au métier source connu", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[metier] ), NOT ISBLANK ( Offres[metier] ) ) ) )", "#,0",
     "Métier de la nomenclature CSP (CSP seulement)."),
    ("5. Métiers", "Métiers source distincts", "DISTINCTCOUNTNOBLANK ( Offres[metier] )", "#,0",
     "Nomenclature de la source CSP ; jamais additionné aux métiers ROME."),
    ("5. Métiers", "Offres au métier ROME connu", "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[code_rome] ), NOT ISBLANK ( Offres[code_rome] ) ) ) )", "#,0",
     "Code ROME fourni par La Bonne Alternance (LBA seulement)."),
    ("5. Métiers", "Métiers ROME distincts", "DISTINCTCOUNTNOBLANK ( Offres[code_rome] )", "#,0",
     "Nombre de codes de fiche ROME distincts."),
    ("5. Métiers", "Part du métier ROME",
     "DIVIDE ( [Offres au métier ROME connu], CALCULATE ( [Offres au métier ROME connu], REMOVEFILTERS ( MetierROME ) ) )", "0.0 %",
     "Numérateur et dénominateur : offres au code ROME connu."),
    ("6. Compétences", "Offres avec compétence détectée", "CALCULATE ( [Offres (nombre)], Offres[nb_competences] > 0 )", "#,0",
     "Offres avec au moins une compétence détectée (dictionnaire fermé)."),
    ("6. Compétences", "Offres citant la compétence", "DISTINCTCOUNT ( OffreCompetence[id_offre] )", "#,0",
     "Offres DISTINCTES citant la compétence filtrée ; calculé sur la table de liaison, filtrée par Offres et Competence."),
    ("6. Compétences", "Occurrences de compétences", "COUNTROWS ( OffreCompetence )", "#,0",
     "Couples offre–compétence : une offre citant 3 compétences compte 3 fois. Ne pas confondre avec un nombre d'offres."),
    ("6. Compétences", "Part des offres citant la compétence",
     "DIVIDE ( [Offres citant la compétence], CALCULATE ( [Offres avec compétence détectée], REMOVEFILTERS ( Competence ) ) )", "0.0 %",
     "Dénominateur : offres avec au moins une compétence détectée."),
    ("6. Compétences", "Couverture des compétences", "DIVIDE ( [Offres avec compétence détectée], [Offres (nombre)] )", "0.0 %",
     "Part des offres avec au moins une compétence détectée."),
    ("6. Compétences", "Offres (filtrées par compétence)",
     "CALCULATE ( [Offres (nombre)], CROSSFILTER ( OffreCompetence[id_offre], Offres[id_offre], BOTH ) )", "#,0",
     "Offres filtrées par la compétence choisie : propagation Competence → OffreCompetence → Offres activée dans cette seule mesure."),
    ("7. Dates", "Offres à la date absente", "CALCULATE ( [Offres (nombre)], Offres[qualite_date_publication] = \"absente\" )", "#,0",
     "Sans date de publication dans la source (54 offres LBA au 08/12/2026)."),
    ("7. Dates", "Offres datées après la collecte",
     "CALCULATE ( [Offres (nombre)], Offres[qualite_date_publication] = \"postérieure à la collecte\" )", "#,0",
     "Date de publication postérieure à la date de collecte : conservée, signalée."),
    ("7. Dates", "Offres des mois incomplets", "CALCULATE ( [Offres (nombre)], Offres[periode_incomplete] = TRUE () )", "#,0",
     "Offres publiées le mois de la collecte ou après : effectifs mensuels incomplets."),
    ("7. Dates", "Offres publiées (mois complets)",
     "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[periode_incomplete] ), Offres[periode_incomplete] == FALSE () ) ), Offres[qualite_date_publication] = \"renseignée\" )", "#,0",
     "Mesure des courbes : exclut les mois incomplets et les dates postérieures à la collecte, sans modifier les données."),
    ("8. Qualité", "Taux de remplissage du métier", "DIVIDE ( [Offres au métier source connu] + [Offres au métier ROME connu], [Offres (nombre)] )", "0.0 %",
     "Offres avec un métier (source ou ROME). Les deux nomenclatures ne se recouvrent pas (sources différentes)."),
    ("8. Qualité", "Taux de remplissage de la ville", "DIVIDE ( CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[ville] ), LEN ( Offres[ville] ) > 0 ) ) ), [Offres (nombre)] )", "0.0 %",
     "Part des offres dont la ville est renseignée : ni vide ni chaîne vide (350 chaînes vides dans la source, comme le KPI Python)."),
    ("8. Qualité", "Taux de remplissage de l'employeur", "DIVIDE ( CALCULATE ( [Offres (nombre)], NOT ISBLANK ( Offres[entreprise] ) ), [Offres (nombre)] )", "0.0 %",
     "Part des offres dont l'employeur est renseigné."),
    ("9. Textes", "Base texte offres", "\"sur \" & FORMAT ( [Offres (nombre)], \"# ##0\" ) & \" offres\"", None,
     "Dénominateur affiché sous les cartes."),
    ("9. Textes", "Base texte statut", "\"sur \" & FORMAT ( [Offres au statut connu], \"# ##0\" ) & \" offres au statut connu\"", None,
     "Dénominateur affiché sous les cartes de statut."),
]


def declaration_mesure(dossier, nom, expr, fmt, desc, lineage_tag):
    """Lignes TMDL d'une mesure ; le nom passe par nom_tmdl (ex. 'Taux d''offres actives')."""
    lignes = [f"\t/// {desc}", f"\tmeasure {nom_tmdl(nom)} = {expr}"]
    if fmt:
        lignes.append(f"\t\tformatString: {fmt}")
    lignes += [f"\t\tdisplayFolder: {dossier}", f"\t\tlineageTag: {lineage_tag}", ""]
    return "\n".join(lignes) + "\n"


# ── Table calculée Controle : indicateurs de concordance (mêmes clés que le script Python) ─────────────
def groupe(indicateur, colonne, table="Offres"):
    return (f'SELECTCOLUMNS ( FILTER ( ADDCOLUMNS ( VALUES ( {colonne} ), "n", CALCULATE ( COUNTROWS ( {table} ) ) ), '
            f'NOT ISBLANK ( {colonne} ) && [n] > 0 ), "indicateur", "{indicateur}", "dimension", {colonne}, "valeur", [n] )')


def total(indicateur, expr):
    return f'ROW ( "indicateur", "{indicateur}", "dimension", "total", "valeur", {expr} )'


def par_mesure(indicateur, colonne, mesures):
    """Mesures du modèle évaluées pour chaque valeur de `colonne` (contexte de filtre d'un segment ou d'un axe).
    mesures : [(suffixe, mesure)] ; dimension = valeur de la colonne, suivie de « |suffixe » si suffixe.
    Une valeur vide (BLANK) ou nulle n'est pas exportée : la référence Python n'a que les effectifs non nuls."""
    blocs = []
    for suffixe, mesure in mesures:
        dimension = f'{colonne} & "|{suffixe}"' if suffixe else colonne
        blocs.append(f'SELECTCOLUMNS ( FILTER ( ADDCOLUMNS ( VALUES ( {colonne} ), "n", {mesure} ), '
                     f'NOT ISBLANK ( {colonne} ) && NOT ISBLANK ( [n] ) && [n] <> 0 ), '
                     f'"indicateur", "{indicateur}", "dimension", {dimension}, "valeur", [n] )')
    return blocs


def ppm(indicateur, expr):
    """Taux exporté en parties par million, entier (arrondi DAX ROUND : demi vers l'extérieur)."""
    return total(indicateur, f"CONVERT ( ROUND ( {expr} * 1000000, 0 ), INTEGER )")


ECART = ("( [Offres actives à la date de référence] + [Offres hors période à la date de référence] "
         "+ [Offres au statut inconnu] - [Offres (nombre)] )")
STATUTS = [("actives", "[Offres actives à la date de référence]"),
           ("hors_periode", "[Offres hors période à la date de référence]"),
           ("inconnues", "[Offres au statut inconnu]")]


parties = [
    total("offres", "[Offres (nombre)]"),
    groupe("offres_par_source", "Offres[source]"),
    groupe("offres_par_region", "Offres[region]"),
    groupe("offres_par_mois", "'Date'[mois]"),
    total("offres_statut_connu", "[Offres au statut connu]"),
    total("offres_actives", "[Offres actives à la date de référence]"),
    total("offres_region_connue", "[Offres à la région connue]"),
    total("offres_contrat_connu", "[Offres au contrat connu]"),
    groupe("offres_par_contrat", "Offres[contrat]"),
    total("metiers_source_distincts", "[Métiers source distincts]"),
    total("metiers_rome_distincts", "[Métiers ROME distincts]"),
    total("offres_avec_competence", "[Offres avec compétence détectée]"),
    groupe("offres_par_competence", "OffreCompetence[competence]", "OffreCompetence"),
    total("annonces_distinctes_apres_regroupement", "[Annonces distinctes après regroupement]"),
    # ── Ajouts après audit : partition des statuts, contextes de filtre, parts, cartes et taux des pages ──
    total("offres_hors_periode", "[Offres hors période à la date de référence]"),
    total("offres_statut_inconnu", "[Offres au statut inconnu]"),
    total("ecart_partition_statut", "CONVERT ( [Offres actives à la date de référence] + "
          "[Offres hors période à la date de référence] + [Offres au statut inconnu] - [Offres (nombre)], INTEGER )"),
    *par_mesure("offres_par_source_et_statut", "Offres[source]", STATUTS),
    *par_mesure("statut_sous_segment", "Offres[statut_date_reference]", STATUTS),
    # Écart de partition sous d'autres contextes : nul partout, donc aucune ligne attendue (toute ligne = anomalie).
    *par_mesure("ecart_partition_par_region", "Geographie[region_affichage]", [("", ECART)]),
    *par_mesure("ecart_partition_par_mois", "'Date'[mois]", [("", ECART)]),
    total("offres_region_inconnue",
          "CALCULATE ( [Offres (nombre)], KEEPFILTERS ( FILTER ( ALL ( Offres[region] ), ISBLANK ( Offres[region] ) ) ) )"),
    total("parts_regionales_somme_ppm",
          "CONVERT ( ROUND ( SUMX ( VALUES ( Geographie[region_affichage] ), [Part de la région] ) * 1000000, 0 ), INTEGER )"),
    *par_mesure("offres_par_region_affichage", "Geographie[region_affichage]", [("", "[Offres (nombre)]")]),
    total("offres_mois_complets", "[Offres publiées (mois complets)]"),
    *par_mesure("offres_mois_complets_par_mois", "'Date'[mois]", [("", "[Offres publiées (mois complets)]")]),
    total("offres_mois_incomplets", "[Offres des mois incomplets]"),
    total("offres_date_absente", "[Offres à la date absente]"),
    total("offres_datees_apres_collecte", "[Offres datées après la collecte]"),
    groupe("offres_par_qualite_date", "Offres[qualite_date_publication]"),
    total("occurrences_competences", "[Occurrences de compétences]"),
    *par_mesure("offres_citant_competence", "Competence[competence]", [("", "[Offres citant la compétence]")]),
    *par_mesure("offres_par_metier_rome", "MetierROME[metier_rome]", [("", "[Offres (nombre)]")]),
    ppm("couverture_statut_ppm", "[Couverture du statut]"),
    ppm("couverture_geographique_ppm", "[Couverture géographique]"),
    ppm("couverture_contrat_ppm", "[Couverture du contrat]"),
    ppm("couverture_competences_ppm", "[Couverture des compétences]"),
    ppm("taux_metier_ppm", "[Taux de remplissage du métier]"),
    ppm("taux_ville_ppm", "[Taux de remplissage de la ville]"),
    ppm("taux_employeur_ppm", "[Taux de remplissage de l'employeur]"),
]
source = "UNION (\n" + ",\n".join("\t\t\t\t\t" + p for p in parties) + "\n\t\t\t\t)"
controle = f'''/// Indicateurs de contrôle recalculés par le modèle (indicateur, dimension, valeur), mêmes clés que
/// notebooks/controle_concordance_powerbi.py. Exporté puis comparé au Parquet, à MongoDB et aux KPI Python.
table Controle
	lineageTag: {tag()}

	column indicateur
		dataType: string
		lineageTag: {tag()}
		summarizeBy: none
		isNameInferred
		sourceColumn: [indicateur]

		annotation SummarizationSetBy = Automatic

	column dimension
		dataType: string
		lineageTag: {tag()}
		summarizeBy: none
		isNameInferred
		sourceColumn: [dimension]

		annotation SummarizationSetBy = Automatic

	column valeur
		dataType: int64
		formatString: 0
		lineageTag: {tag()}
		summarizeBy: none
		isNameInferred
		sourceColumn: [valeur]

		annotation SummarizationSetBy = Automatic

	partition Controle = calculated
		mode: import
		source =
				{source}

	annotation PBI_Id = {uuid.uuid4().hex}

'''


def main(projet):
    DEF = Path(projet) / "WORKREPERE.SemanticModel" / "definition"
    T = DEF / "tables"
    # ── Offres : 3 colonnes de qualité des dates, puis mesures ──
    offres = lire(T / "Offres.tmdl")
    offres = remplacer(offres, '"url_offre", "competences"}', '"url_offre", "date_reference_collecte", "qualite_date_publication", "periode_incomplete", "competences"}')
    offres = remplacer(offres, "\tpartition Offres = m\n", colonnes + "\tpartition Offres = m\n")
    blocs = [declaration_mesure(*m, tag()) for m in MESURES]
    debut_colonnes = offres.index("\t/// Identifiant stable")
    offres = offres[:debut_colonnes] + "".join(blocs) + offres[debut_colonnes:]
    ecrire(T / "Offres.tmdl", offres)

    # ── Date : calendrier protégé si aucune date n'est disponible ──────────────────────────────────────────
    date = lire(T / "Date.tmdl")
    date = remplacer(date,
        "\t\t\t\t    Debut = #date(Date.Year(List.Min(Publications)), 1, 1),\n\t\t\t\t    Fin = #date(Date.Year(List.Max(Publications)), 12, 31),\n",
        "\t\t\t\t    Annees = if List.IsEmpty(Publications) then {Date.Year(DateTime.LocalNow())} else {Date.Year(List.Min(Publications)), Date.Year(List.Max(Publications))},\n"
        "\t\t\t\t    Debut = #date(List.Min(Annees), 1, 1),\n\t\t\t\t    Fin = #date(List.Max(Annees), 12, 31),\n")
    ecrire(T / "Date.tmdl", date)

    # ── OffreCompetence : unicité des couples et absence de compétence vide, sinon erreur explicite ─────────
    oc = lire(T / "OffreCompetence.tmdl")
    oc = remplacer(oc,
        "\t\t\t\t    Types = Table.TransformColumnTypes(Renomme, {{\"competence\", type text}})\n\t\t\t\tin\n\t\t\t\t    Types\n",
        "\t\t\t\t    Types = Table.TransformColumnTypes(Renomme, {{\"competence\", type text}}),\n"
        "\t\t\t\t    Controle = if List.Contains(Types[competence], null) then error \"OffreCompetence : compétence vide\"\n"
        "\t\t\t\t               else if Table.RowCount(Table.Distinct(Types, {\"id_offre\", \"competence\"})) <> Table.RowCount(Types)\n"
        "\t\t\t\t               then error \"OffreCompetence : couple offre–compétence en double\" else Types\n"
        "\t\t\t\tin\n\t\t\t\t    Controle\n")
    ecrire(T / "OffreCompetence.tmdl", oc)

    ecrire(T / "Controle.tmdl", controle)

    model = lire(DEF / "model.tmdl")
    model = remplacer(model, "ref table Competence\n", "ref table Competence\nref table Controle\n")
    ecrire(DEF / "model.tmdl", model)
    print("bloc 3 écrit :", len(MESURES), "mesures ; table Controle :", len(parties), "familles")


if __name__ == "__main__":
    main(sys.argv[1])
