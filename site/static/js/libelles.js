// WORKREPÈRE — libellés d'affichage des codes renvoyés par l'API. Aucun chiffre ici : les données viennent de l'API.

export const SOURCES = {
  choisir_service_public: { court: "CSP", nom: "Choisir le service public", type: "Emploi public" },
  la_bonne_alternance: { court: "LBA", nom: "La Bonne Alternance", type: "Alternance" },
  region_idf: { court: "IDF", nom: "Région Île-de-France", type: "Région Île-de-France" },
};
export const nomSource = (s) => (SOURCES[s] ? SOURCES[s].nom : s || "Source non renseignée");

// Libellé du statut : POINT OUVERT, à valider. L'API renvoie les codes active / expiree / inconnu ;
// « Hors période » est le terme de la documentation et de Power BI, provisoire tant qu'il n'est pas validé.
export const STATUTS = {
  // « Hors période » plutôt qu'« Expirée » : le statut couvre les annonces dont la publication était terminée à la date
  // de référence (277 422) mais aussi celles dont la publication n'avait pas encore commencé (37) — docs/indicateurs.md.
  active: { libelle: "Active à la date source", detail: "Active à la date de référence de la source (pas nécessairement disponible aujourd'hui)", classe: "badge-active" },
  expiree: { libelle: "Hors période", detail: "Hors de la période de publication à la date de référence de la source : publication terminée, ou pas encore commencée", classe: "badge-hors-periode" },
  inconnu: { libelle: "Statut inconnu", detail: "La source ne permet pas de connaître le statut", classe: "badge-inconnu" },
};

/** L'API renvoie une phrase (« active à la date de référence de la source »…) : on la ramène à son code. */
export function codeStatut(phrase) {
  const p = String(phrase || "").toLowerCase();
  if (p.startsWith("active")) return "active";
  if (p.startsWith("expir")) return "expiree";
  return "inconnu";
}

export const CRITERES = {
  metier: "Métier",
  competences: "Compétences",
  localisation: "Localisation",
  contrat: "Type de contrat",
};

export const METHODES_ROME = {
  exacte: "correspondance exacte de libellé",
  exacte_et_romeo: "correspondance exacte, confirmée par ROMEO",
  romeo_verifiee: "suggestion ROMEO vérifiée",
  verification_manuelle: "vérification manuelle",
};
export const CONFIANCES_ROME = { elevee: "élevée", moyenne: "moyenne", faible: "faible" };

// Près de chaque bouton de candidature : le statut vient de la source à sa date de référence, pas d'une vérification en direct.
export const MENTION_DISPONIBILITE = "La disponibilité de cette annonce est à confirmer sur le site du recruteur.";

export const MENTION_CORPUS = "Corpus non représentatif du marché national : il vient surtout de la fonction publique.";
