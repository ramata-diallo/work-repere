// WORKREPÈRE — Requêtes Power Query (langage M) : VERSION PRÉPARATOIRE du 27/11/2026, conservée pour la traçabilité.
// CE FICHIER NE DÉCRIT PLUS LE MODÈLE. Les requêtes réellement utilisées et testées dans Power BI sont dans
// projet/WORKREPERE.SemanticModel/definition/ (partition de chaque table et expressions.tmdl). Comparaison du
// 08/12/2026 : seules OffresBrutes et Competence sont identiques ; Offres, Date, Geographie, Source, NbLignes et
// SchemaOffres ont été réécrites lors des blocs 1 et 2 (29/11/2026).
// Principe : Power Query ne nettoie pas (le nettoyage est fait et testé dans le pipeline Python) ;
// il lit l'export contrôlé, fixe les types, crée des étiquettes d'affichage et des tables de dimension.
// Aucune donnée n'est modifiée : les étiquettes sont des colonnes AJOUTÉES.
// À vérifier dans Power BI : voir la mention « À VÉRIFIER » de chaque requête.

// ─────────────────────────────────────────────────────────────────────────────
// 0. Paramètre : dossier des exports (aucun chemin personnel écrit en dur)
//    Accueil > Gérer les paramètres > Nouveau : DossierDonnees, type Texte,
//    valeur = chemin absolu de data\processed sur le poste (à saisir dans Power BI).
// ─────────────────────────────────────────────────────────────────────────────

// ─────────────────────────────────────────────────────────────────────────────
// 1. Requête « OffresBrutes » (non chargée dans le modèle : clic droit > décocher « Activer le chargement »)
//    À VÉRIFIER : le connecteur Parquet lit les 340 311 lignes et 40 colonnes ; types des colonnes
//    `offre_active_au_fichier` (booléen avec vides), `date_publication` (horodatage), `competences` (liste).
// ─────────────────────────────────────────────────────────────────────────────
let
    Source = Parquet.Document(File.Contents(DossierDonnees & "\offres_clean.parquet"))
in
    Source

// ─────────────────────────────────────────────────────────────────────────────
// 2. Requête « Offres » : table de faits (une ligne par offre)
// ─────────────────────────────────────────────────────────────────────────────
let
    Source = OffresBrutes,
    // La description (texte long) n'est pas utile aux visuels : on la retire pour alléger le modèle.
    Colonnes = Table.SelectColumns(Source, {
        "id_offre", "source", "sous_source", "titre", "entreprise", "ville", "departement", "region",
        "contrat", "contrat_detail", "metier", "code_rome", "metier_rome", "versant", "categorie",
        "niveau_diplome", "date_publication", "date_fin_publication", "offre_active_au_fichier",
        "statut_offre", "groupe_similaire", "similarite_description", "url_offre", "competences"}),
    Types = Table.TransformColumnTypes(Colonnes, {
        {"date_publication", type datetime}, {"date_fin_publication", type datetime},
        {"offre_active_au_fichier", type logical}}),
    // Date sans heure, pour la relation avec la table Date
    AvecDate = Table.AddColumn(Types, "date", each if [date_publication] = null then null else Date.From([date_publication]), type date),
    // Nombre de compétences détectées (0 si liste vide ou absente) — sert au dénominateur des compétences
    AvecNbComp = Table.AddColumn(AvecDate, "nb_competences",
        each if [competences] = null then 0 else List.Count([competences]), Int64.Type),
    // Étiquettes d'affichage : les valeurs d'origine restent dans leurs colonnes
    Etiquettes = Table.AddColumn(AvecNbComp, "departement_affichage",
        each if [departement] = null then "Non renseigné"
             else if Text.Contains([departement], ",") then "Plusieurs départements"
             else [departement], type text),
    Region = Table.AddColumn(Etiquettes, "region_affichage", each if [region] = null then "Non renseignée" else [region], type text),
    Contrat = Table.AddColumn(Region, "contrat_affichage", each if [contrat] = null then "Non renseigné" else [contrat], type text),
    Statut = Table.AddColumn(Contrat, "statut_date_reference",
        each if [offre_active_au_fichier] = null then "Statut indisponible"
             else if [offre_active_au_fichier] then "Active à la date de référence"
             else "Hors période à la date de référence", type text),
    // Clé géographique : un couple département affiché | région affichée (gère les vides et les départements multiples)
    CleGeo = Table.AddColumn(Statut, "cle_geo", each [departement_affichage] & "|" & [region_affichage], type text),
    SansListe = Table.RemoveColumns(CleGeo, {"competences"})
in
    SansListe

// ─────────────────────────────────────────────────────────────────────────────
// 3. Requête « OffreCompetence » : table de liaison (une ligne par couple offre–compétence)
//    À VÉRIFIER : si la colonne liste du Parquet n'est pas lisible, utiliser la variante 3 bis (CSV).
// ─────────────────────────────────────────────────────────────────────────────
let
    Source = Table.SelectColumns(OffresBrutes, {"id_offre", "competences"}),
    NonVides = Table.SelectRows(Source, each [competences] <> null and List.Count([competences]) > 0),
    Developpe = Table.ExpandListColumn(NonVides, "competences"),
    Renomme = Table.RenameColumns(Developpe, {{"competences", "competence"}}),
    Types = Table.TransformColumnTypes(Renomme, {{"competence", type text}})
in
    Types

// 3 bis. Variante de repli : lecture des compétences dans le CSV (colonne JSON « ["Python", "SQL"] »)
let
    Csv = Csv.Document(File.Contents(DossierDonnees & "\offres_clean.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Entetes = Table.PromoteHeaders(Csv, [PromoteAllScalars = true]),
    Source = Table.SelectColumns(Entetes, {"id_offre", "competences"}),
    Listes = Table.TransformColumns(Source, {{"competences", each try Json.Document(_) otherwise {}, type list}}),
    NonVides = Table.SelectRows(Listes, each List.Count([competences]) > 0),
    Developpe = Table.ExpandListColumn(NonVides, "competences"),
    Renomme = Table.RenameColumns(Developpe, {{"competences", "competence"}})
in
    Renomme

// ─────────────────────────────────────────────────────────────────────────────
// 4. Dimensions dérivées de la table de faits (valeurs distinctes)
// ─────────────────────────────────────────────────────────────────────────────
// 4a. « Geographie » : une ligne par couple département | région
let
    Source = Table.SelectColumns(Offres, {"cle_geo", "departement_affichage", "region_affichage"}),
    Distinct = Table.Distinct(Source)
in
    Distinct

// 4b. « MetierROME » : une ligne par code ROME (702 codes et 702 libellés, mesurés le 27/11/2026)
let
    Source = Table.SelectColumns(Offres, {"code_rome", "metier_rome"}),
    NonVides = Table.SelectRows(Source, each [code_rome] <> null),
    Distinct = Table.Distinct(NonVides),
    // Garde-fou : un code ne doit avoir qu'un libellé ; sinon la relation échouera (signal voulu)
    Controle = if Table.RowCount(Distinct) = List.Count(List.Distinct(Distinct[code_rome])) then Distinct
               else error "MetierROME : un code ROME a plusieurs libellés"
in
    Controle

// 4c. « Competence » : une ligne par compétence du dictionnaire présente dans les données
let
    Source = Table.Distinct(Table.SelectColumns(OffreCompetence, {"competence"}))
in
    Source

// 4d. « Source » : table saisie (3 lignes), dates de référence des statuts
//     CSP : date d'extraction lue dans le nom du fichier (22/11/2026) ; LBA : lastUpdate du manifeste
//     (26/11/2026 02:01 UTC) ; Région IDF : aucun statut calculé.
let
    Source = #table(
        type table [source = text, nom_source = text, nature = text, date_reference_statut = nullable date, ordre = Int64.Type],
        {
            {"choisir_service_public", "Choisir le Service Public", "Fonction publique — historique des publications", #date(2026, 11, 22), 1},
            {"la_bonne_alternance", "La Bonne Alternance", "Alternance — stock d'offres actives", #date(2026, 11, 26), 2},
            {"region_idf", "Région Île-de-France", "Un employeur public", null, 3}
        })
in
    Source

// ─────────────────────────────────────────────────────────────────────────────
// 5. « CompletudeSource » : remplissage par champ et par source (table agrégée, petite)
//    Le registre des champs sans objet reprend CHAMPS_NON_APPLICABLES (src/adaptateurs.py).
// ─────────────────────────────────────────────────────────────────────────────
let
    Champs = {"titre", "metier", "metier_rome", "entreprise", "region", "contrat", "date_publication",
              "offre_active_au_fichier", "versant", "categorie", "niveau_diplome", "url_offre"},
    SansObjet = {{"choisir_service_public", "sous_source"}, {"region_idf", "sous_source"},
                 {"la_bonne_alternance", "statut_emploi"}, {"la_bonne_alternance", "versant"},
                 {"la_bonne_alternance", "categorie"}},
    Groupes = Table.Group(OffresBrutes, {"source"},
        List.Transform(Champs, (c) => {c, (t) => List.Count(List.Select(Table.Column(t, c),
            each _ <> null and (not (_ is text) or Text.Trim(_) <> ""))), Int64.Type})
        & {{"total", each Table.RowCount(_), Int64.Type}}),
    Lignes = Table.UnpivotOtherColumns(Groupes, {"source", "total"}, "champ", "renseignees"),
    Applicable = Table.AddColumn(Lignes, "sans_objet", each List.Contains(SansObjet, {[source], [champ]}), type logical),
    Taux = Table.AddColumn(Applicable, "taux", each if [sans_objet] then null else [renseignees] / [total], type number)
in
    Taux
