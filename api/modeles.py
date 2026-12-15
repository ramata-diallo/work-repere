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


class PageOffres(BaseModel):
    page: int
    taille: int
    total: int
    offres: list[OffreResume]


class ProfilCandidat(Strict):
    """Préférences professionnelles uniquement ; le profil n'est ni enregistré ni journalisé."""
    metier: str | None = Field(None, max_length=100, description="Métier recherché, en texte libre")
    competences: list[Competence] = Field(default_factory=list, max_length=len(COMPETENCES))
    departement: str | None = Field(None, pattern=r"^(0[1-9]|[1-8]\d|9[0-5]|2A|2B|97[1-6])$")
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
