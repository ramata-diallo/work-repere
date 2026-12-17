// WORKREPÈRE — service unique d'accès à l'API FastAPI. Le navigateur ne parle qu'à FastAPI (jamais à MongoDB),
// sans identifiant ni secret. Gère : erreurs HTTP, indisponibilité, délai maximal, annulation des réponses obsolètes,
// cache mémoire des agrégats. Aucune donnée de remplacement n'est fabriquée si l'API ne répond pas.

const BASE = (window.WR_CONFIG && window.WR_CONFIG.api) || "http://127.0.0.1:8000";
const DELAI_MS = 20000;
// Moteur V7 : la première requête peut attendre la fin du chargement de l'index (préchargé par le lanceur, état
// affiché par /api/v7/etat) ; délai plus long pour ces seules routes, en plus du préchargement.
const DELAI_V7_MS = 45000;

export class ErreurApi extends Error {
  constructor(message, { statut = null, erreurs = [], reseau = false, annulee = false, delai = false } = {}) {
    super(message);
    Object.assign(this, { statut, erreurs, reseau, annulee, delai });
  }
}

const MESSAGES = {
  404: "Élément introuvable.",
  422: "Requête refusée : un critère n'est pas valide.",
  503: "Recherche trop large ou trop longue : précisez les critères.",
  500: "Erreur interne du serveur.",
};

const enCours = new Map();   // clé logique -> AbortController (une seule requête vivante par clé)

async function requete(chemin, { params = null, methode = "GET", corps = null, brut = null, cle = null, delai = DELAI_MS } = {}) {
  const url = new URL(BASE + chemin);
  if (params) {
    for (const [nom, valeur] of Object.entries(params)) {
      if (valeur !== undefined && valeur !== null && valeur !== "") url.searchParams.set(nom, valeur);
    }
  }
  if (cle && enCours.has(cle)) enCours.get(cle).abort();      // la réponse précédente devient obsolète
  const controle = new AbortController();
  if (cle) enCours.set(cle, controle);
  let expire = false;
  const minuteur = window.setTimeout(() => { expire = true; controle.abort(); }, delai);
  try {
    const reponse = await fetch(url, {
      method: methode,
      headers: brut ? { "Content-Type": "application/octet-stream" } : corps ? { "Content-Type": "application/json" } : undefined,
      body: brut || (corps ? JSON.stringify(corps) : undefined),
      signal: controle.signal,
      credentials: "omit",
      cache: "no-store",
    });
    let donnees = null;
    try { donnees = await reponse.json(); } catch { donnees = null; }
    if (!reponse.ok) {
      const detail = donnees && typeof donnees.detail === "string" ? donnees.detail : null;
      throw new ErreurApi(detail || MESSAGES[reponse.status] || `Erreur ${reponse.status}.`,
        { statut: reponse.status, erreurs: (donnees && donnees.erreurs) || [] });
    }
    return donnees;
  } catch (e) {
    if (e instanceof ErreurApi) throw e;
    if (expire) throw new ErreurApi("Le serveur de données ne répond pas dans les délais.", { reseau: true, delai: true });
    if (controle.signal.aborted) throw new ErreurApi("Requête remplacée par une plus récente.", { annulee: true });
    throw new ErreurApi("Le serveur de données (API WORKREPÈRE) est injoignable.", { reseau: true });
  } finally {
    window.clearTimeout(minuteur);
    if (cle && enCours.get(cle) === controle) enCours.delete(cle);
  }
}

// Fichier binaire (CV fictif) : mêmes règles d'erreur que requete(), sans lecture JSON du contenu.
async function fichier(chemin) {
  let reponse;
  try { reponse = await fetch(BASE + chemin, { credentials: "omit", cache: "no-store" }); } catch {
    throw new ErreurApi("Le serveur de données (API WORKREPÈRE) est injoignable.", { reseau: true });
  }
  if (!reponse.ok) throw new ErreurApi(MESSAGES[reponse.status] || `Erreur ${reponse.status}.`, { statut: reponse.status });
  return reponse.arrayBuffer();
}

const cache = new Map();
function enCache(cle, fabrique) {
  if (!cache.has(cle)) {
    const promesse = fabrique().catch((e) => { cache.delete(cle); throw e; });   // une erreur n'est jamais mise en cache
    cache.set(cle, promesse);
  }
  return cache.get(cle);
}

// ── Points d'accès FastAPI réellement implémentés (api/main.py) ──
export const api = {
  /** GET /api/sante */
  sante: () => requete("/api/sante"),
  /** GET /api/indicateurs (agrégats France entière, cache 5 min côté serveur) */
  indicateurs: () => enCache("indicateurs", () => requete("/api/indicateurs")),
  /** GET /api/referentiels (sources, régions, contrats, compétences, statuts, codes ROME natifs) */
  referentiels: () => enCache("referentiels", () => requete("/api/referentiels")),
  /** GET /api/offres : filtres et pagination côté serveur (taille ≤ 50, page ≤ 500) */
  offres: (params, cle = "offres") => requete("/api/offres", { params, cle }),
  /** Nombre d'annonces pour un filtre : GET /api/offres avec taille=1 (seul « total » est lu). */
  compter: (params, cle = null) => requete("/api/offres", { params: { ...params, page: 1, taille: 1 }, cle }).then((r) => r.total),
  /** GET /api/offres/{id_offre} */
  offre: (id) => requete(`/api/offres/${encodeURIComponent(id)}`, { cle: "offre" }),
  /** GET /api/metiers-rome/{code_rome} */
  ficheRome: (code) => enCache(`fiche:${code}`, () => requete(`/api/metiers-rome/${encodeURIComponent(code)}`)),
  /** POST /api/matching (le profil n'est ni enregistré ni journalisé côté serveur) */
  matching: (profil) => requete("/api/matching", { methode: "POST", corps: profil, cle: "matching" }),
  /** Moteur V7 expérimental (référentiel enrichi, index dérivé) ; la V6 reste le moteur par défaut. */
  matchingV7: (profil) => requete("/api/matching/v7", { methode: "POST", corps: profil, cle: "matching", delai: DELAI_V7_MS }),
  analyserCvV7: (fichier, format) => requete("/api/profil/cv/v7", { methode: "POST", params: { format }, brut: fichier, cle: "cv", delai: DELAI_V7_MS }),
  competencesV7: (q) => requete("/api/v7/competences", { params: { q }, cle: "competences-v7", delai: DELAI_V7_MS }),
  /** GET /api/v7/catalogue-competences : compétences par secteur (regroupement ergonomique) et savoir-être */
  catalogueV7: () => enCache("catalogue-v7", () => requete("/api/v7/catalogue-competences", { delai: DELAI_V7_MS })),
  /** GET /api/v7/profils-demo : les 10 profils fictifs sectoriels du banc de comparaison */
  profilsDemoV7: () => enCache("profils-demo", () => requete("/api/v7/profils-demo", { delai: DELAI_V7_MS })),
  /** GET /api/v7/cv-demo : CV fictifs disponibles (docs/demo/v7) */
  cvDemo: () => enCache("cv-demo", () => requete("/api/v7/cv-demo")),
  /** GET /api/v7/cv-demo/{code} : contenu du CV fictif, ensuite analysé par POST /api/profil/cv/v7 */
  fichierCvDemo: (code) => fichier(`/api/v7/cv-demo/${encodeURIComponent(code)}`),
  /** GET /api/v7/etat : pret, chargement, non_charge ou indisponible (ne déclenche pas le chargement) */
  etatV7: () => requete("/api/v7/etat", { cle: "etat-v7" }),
  /** POST /api/profil/cv : fichier lu en mémoire par l'API locale, propositions renvoyées, rien n'est conservé */
  analyserCv: (fichier, format) => requete("/api/profil/cv", { methode: "POST", params: { format }, brut: fichier, cle: "cv" }),

  // ── Extensions en lecture seule (catalogue ROME, couverture, agrégats) : réponses courtes, cache serveur ──
  /** GET /api/metiers-rome : catalogue des 1 923 fiches (q = code, intitulé ou appellation ; pagination ≤ 50) */
  catalogueRome: (params, cle = "catalogue") => requete("/api/metiers-rome", { params, cle }),
  /** GET /api/metiers-rome/domaines */
  domainesRome: () => enCache("domaines", () => requete("/api/metiers-rome/domaines")),
  /** GET /api/metiers-rome/{code}/appellations */
  appellations: (code) => enCache(`appellations:${code}`, () => requete(`/api/metiers-rome/${encodeURIComponent(code)}/appellations`)),
  /** GET /api/couverture-rome : natif, déduit, global, sans code, référentiel */
  couvertureRome: () => enCache("couverture", () => requete("/api/couverture-rome")),
  /** GET /api/indicateurs/departements (?region, ?source) */
  departements: (params = {}) => enCache(`dep:${params.region || ""}:${params.source || ""}`, () => requete("/api/indicateurs/departements", { params })),
  /** GET /api/indicateurs/mois (mois complets seulement ; ?region, ?source) */
  mois: (params = {}) => enCache(`mois:${params.region || ""}:${params.source || ""}`, () => requete("/api/indicateurs/mois", { params })),
  /** GET /api/indicateurs/metiers (nomenclature = source | rome_natif | rome_deduit) */
  metiers: (params) => enCache(`met:${new URLSearchParams(params)}`, () => requete("/api/indicateurs/metiers", { params })),
  /** GET /api/indicateurs/qualite : champs renseignés par source */
  qualite: () => enCache("qualite", () => requete("/api/indicateurs/qualite")),
};

/** Exécute des fonctions asynchrones avec un parallélisme borné (évite de saturer l'API locale). */
export async function parLots(taches, parallele = 4) {
  const resultats = new Array(taches.length);
  let index = 0;
  async function ouvrier() {
    while (index < taches.length) {
      const i = index++;
      try { resultats[i] = { ok: true, valeur: await taches[i]() }; }
      catch (e) { resultats[i] = { ok: false, erreur: e }; }
    }
  }
  await Promise.all(Array.from({ length: Math.min(parallele, taches.length) }, ouvrier));
  return resultats;
}
