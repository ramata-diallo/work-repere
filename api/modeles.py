"""Schémas des requêtes et réponses de l'API (Pydantic) : types, longueurs et valeurs autorisées."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from competences import COMPETENCES
from matching import CONTRATS

Competence = Literal[tuple(COMPETENCES)]  # type: ignore[valid-type]
Contrat = Literal[CONTRATS]  # type: ignore[valid-type]
Statut = Literal["active", "expiree", "inconnu"]
Source = Literal["choisir_service_public", "la_bonne_alternance", "region_idf"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")      # tout champ inattendu est refusé (422)


class OffreResume(BaseModel):
    id_offre: str
    titre: str | None = None
    entreprise: str | None = None
    ville: str | None = None
    departement: str | None = None
    region: str | None = None
    contrat: str | None = None
    source: str
    date_publication: datetime | None = None
    statut: str = Field(description="active / expirée à la date de référence de la source, ou statut inconnu")
    competences: list[str] = []


class OffreDetail(OffreResume):
    metier: str | None = None
    code_rome: str | None = None
    metier_rome: str | None = None
    description: str | None = None
    url_offre: str | None = Field(None, description="Lien d'origine (http/https uniquement, contrôlé au nettoyage)")
    niveau_diplome: str | None = None
    date_reference_collecte: datetime | None = None
    qualite_date_publication: str | None = None
    # Enrichissement ROME : valeurs DÉDUITES (table de correspondance validée), séparées du code natif
    code_rome_enrichi: str | None = Field(None, description="Code de fiche ROME déduit du libellé métier de la source")
    metier_rome_enrichi: str | None = None
    appellation_rome_enrichie: str | None = None
    methode_rome_enrichi: str | None = None
    confiance_rome_enrichi: str | None = None


class FicheRome(BaseModel):
    """Description GÉNÉRALE d'un métier selon le référentiel ROME : ce ne sont pas les exigences d'une offre."""
    code_rome: str
    libelle_rome: str
    domaine_professionnel: str | None = None
    definition: str | None = None
    acces_metier: str | None = None
    savoir_faire: list[str] = []
    savoir_faire_coeur_metier: list[str] = []
    savoirs: list[str] = []
    savoir_etre: list[str] = []
    contexte_travail: list[str] = []
    mobilites: list[str] = []
    version_rome: str
    avertissement: str = ("Compétences et activités habituellement associées à ce métier dans le référentiel ROME "
                          "(France Travail) ; elles ne sont pas des exigences formulées par l'employeur.")


class MetierCatalogue(BaseModel):
    """Fiche du référentiel ROME dans le catalogue : consultable avec ou sans offre associée."""
    code_rome: str
    libelle_rome: str
    domaine_professionnel: str | None = None
    code_domaine: str | None = None
    offres_natives: int = Field(description="Offres dont la source fournit ce code")
    offres_deduites: int = Field(description="Offres rattachées par correspondance estimée (valeur déduite)")
    correspondance: Literal["code", "intitule", "appellation"] | None = Field(
        None, description="Ce qui correspond à la recherche ; aucune attribution de code aux offres")
    appellations_correspondantes: list[str] = []
    appellations_correspondantes_total: int = 0


class PageMetiers(BaseModel):
    page: int
    taille: int
    total: int
    fiches_referentiel: int
    metiers: list[MetierCatalogue]


class AppellationsRome(BaseModel):
    code_rome: str
    libelle_rome: str
    total: int
    appellations: list[str]
    avertissement: str = ("Intitulés d'emploi rattachés à la fiche dans le référentiel ROME ; ils ne rattachent "
                          "aucune offre à cette fiche.")


class PageOffres(BaseModel):
    page: int
    taille: int
    total: int
    offres: list[OffreResume]


class ProfilCandidat(Strict):
    """Préférences professionnelles uniquement ; le profil n'est ni enregistré ni journalisé."""
    metier: str | None = Field(None, max_length=100, description="Métier recherché, en texte libre")
    competences: list[Competence] = Field(default_factory=list, max_length=len(COMPETENCES))
    departement: str | None = Field(None, pattern=r"^(0[1-9]|[1-8]\d|9[0-5]|2A|2B|97[1-8]|98[678])$")
    region: str | None = Field(None, max_length=60)
    contrat: Contrat | None = None
    contrat_obligatoire: bool = False
    region_obligatoire: bool = False
    actives_seulement: bool = False


class Recommandation(BaseModel):
    rang: int
    score_ajuste: float = Field(description="Sert au classement : compatibilité × (0,5 + 0,5 × couverture)")
    compatibilite: float = Field(description="0–100, sur les critères évaluables ; pas une probabilité d'embauche")
    couverture: float = Field(description="0–100, part pondérée des critères demandés que l'offre permet d'évaluer")
    details: dict[str, float | None]
    competences_communes: list[str]
    competences_manquantes: list[str] = Field(description="Compétences détectées dans l'annonce, absentes du profil")
    criteres_non_evaluables: list[str]
    explication: str
    offre: OffreResume


class ReponseMatching(BaseModel):
    recommandations: list[Recommandation]
    offres_examinees: int
    preselection_tronquee: bool
    avertissement: str = ("Score de compatibilité calculé sur les informations disponibles ; ce n'est pas une probabilité "
                          "d'embauche. Statut observé à la date de référence de chaque source, pas aujourd'hui.")


class MetierPropose(BaseModel):
    libelle: str
    code_rome: str
    appellation_rome: str


class PropositionsCV(BaseModel):
    """Propositions issues d'un CV lu en mémoire : rien n'est enregistré ; l'utilisateur valide avant le matching."""
    metiers_proposes: list[MetierPropose]
    competences_matching: list[str] = Field(description="Compétences du dictionnaire des annonces : utilisables dans le score")
    autres_notions: list[str] = Field(description="Repérées dans le CV, absentes du dictionnaire des annonces : hors score")
    lignes_formations: int = Field(description="Lignes de formation lues (non renvoyées : texte libre du CV)")
    lignes_experiences: int = Field(description="Lignes d'expérience lues (non renvoyées : texte libre du CV)")
    rubriques_reconnues: list[str]
    lexique: str
    avertissement: str = ("Propositions à vérifier. Le CV est lu en mémoire sur ce poste, sans envoi ni conservation ; "
                          "aucune donnée personnelle (nom, âge, coordonnées) n'est extraite ni utilisée dans le score.")



# ── Matching V7 (expérimental) ────────────────────────────────────────────────────────────────────────────────────
class ProfilCandidatV7(Strict):
    """Profil V7 : compétences désignées par leur identifiant du référentiel V7 (voir /api/v7/competences)."""
    metier: str | None = Field(None, max_length=100)
    competences: list[str] = Field(default_factory=list, max_length=40)
    departement: str | None = Field(None, pattern=r"^(0[1-9]|[1-8]\d|9[0-5]|2A|2B|97[1-8]|98[678])$")
    region: str | None = Field(None, max_length=60)
    contrat: Contrat | None = None
    contrat_obligatoire: bool = False
    region_obligatoire: bool = False
    actives_seulement: bool = False


class CompetenceV7(BaseModel):
    skill_id: str
    libelle: str
    type: str | None = None
    categorie: str | None = None


class CompetenceCiteeV7(CompetenceV7):
    modalite: str = Field(description="exige, souhaite, facultatif ou mentionne (formulation de l'annonce)")
    indice: bool = Field(description="Reconnue seulement par une forme nominale : simple indice, pas une exigence")


class RecommandationV7(BaseModel):
    rang: int
    score_ajuste: float
    compatibilite: float
    couverture: float
    details: dict[str, float | None]
    metier_via: str
    competences_observees_communes: list[CompetenceV7]
    competences_referentielles_communes: list[CompetenceV7] = Field(
        description="Compétences de la fiche ROME de l'offre : plausibles, non exigées explicitement par l'annonce")
    competences_non_verifiables: list[CompetenceV7]
    competences_non_mentionnees: list[CompetenceV7] = Field(default_factory=list, description="Absentes d'une description disponible : non demandées, sans être une incompatibilité démontrée")
    modalites: dict[str, dict[str, str]] = Field(default_factory=dict, description="Compétence commune → modalité (exige, souhaite, facultatif, mentionne) et méthode (alias, regle, nominale = indice)")
    competences_offre_non_declarees: list[CompetenceCiteeV7] = Field(
        default_factory=list, description="Compétences citées par l'annonce, absentes du profil (exigées d'abord, indices "
                                          "nominaux en dernier) ; sans effet sur le score, déjà calculé")
    preuves: list[str] = Field(description="Extraits de l'annonce justifiant les compétences observées communes")
    criteres_non_evaluables: list[str]
    niveau_preuve: str = Field(description="observée, référentielle, non vérifiable : indicateur descriptif, pas une probabilité")
    information_offre: str
    explication: str
    offre: OffreResume


class ReponseMatchingV7(BaseModel):
    moteur: str = "V7 expérimental"
    recommandations: list[RecommandationV7]
    offres_examinees: int
    preselection_tronquee: bool
    codes_rome_metier: list[str]
    versions: dict[str, str]
    avertissement: str = ("Moteur enrichi V7.3.1, sélectionné par défaut dans l'interface ; le moteur standard V6 reste "
                          "disponible. Score de compatibilité calculé sur les informations disponibles ; ce n'est pas une "
                          "probabilité d'embauche.")


class CompetenceCV(CompetenceV7):
    preuve: str = Field(description="Terme reconnu tel qu'écrit, sans le texte qui l'entoure")
    contexte: str


class PropositionsCVV7(BaseModel):
    metiers_proposes: list[MetierPropose]
    competences: list[CompetenceCV] = Field(description="Propositions à valider : citées dans le CV, pas forcément maîtrisées")
    lignes_formations: int
    lignes_experiences: int
    referentiel: str
    avertissement: str = ("Propositions à vérifier : retirez ou ajoutez des compétences avant le calcul. Le CV n'est ni "
                          "conservé ni transmis ; aucune donnée personnelle n'est utilisée dans le score.")


class CompetenceSecteurV7(CompetenceV7):
    annonces: int = Field(0, description="Annonces rattachées au secteur (code ROME natif ou déduit) qui la citent")


class SecteurV7(BaseModel):
    code: str
    libelle: str
    annonces: int = Field(0, description="Annonces rattachées au secteur avec au moins une compétence observée")
    peu_represente: bool = Field(False, description="Moins de SEUIL_REPRESENTATIVITE annonces : propositions issues des fiches ROME")
    competences: list[CompetenceSecteurV7]


class CatalogueCompetencesV7(BaseModel):
    secteurs: list[SecteurV7]
    savoir_etre: list[CompetenceSecteurV7]
    competences_recherchables: int = Field(description="Compétences détectables du référentiel, accessibles par la recherche")
    referentiel: str
    methode: str


class ProfilDemoV7(BaseModel):
    nom: str
    secteur: str
    metier: str
    competences: list[CompetenceV7]
    contrat: str | None = None
    region: str | None = None
    contrat_obligatoire: bool = False
    region_obligatoire: bool = False


class CVDemo(BaseModel):
    code: str
    libelle: str
    format: str
