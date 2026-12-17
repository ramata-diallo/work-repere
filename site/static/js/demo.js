// WORKREPÈRE — espace candidat en mode démonstration. Seul module du site qui utilise le stockage local du
// navigateur (localStorage), et uniquement pour des données fictives : profil choisi parmi les 4 CV fictifs,
// modifications du profil, compétences, favoris, candidatures simulées, dernières recommandations.
// Rien n'est envoyé à un serveur ni à un recruteur ; aucune donnée réelle n'est attendue ; aucun compte.
// Les compétences d'un profil viennent de l'extraction V7 réelle du CV fictif (POST /api/profil/cv/v7).
import { api } from "./api.js";

const CLE = "workrepere-demo-v1";
export const PROFIL_DEFAUT = "cv01";

// Identités fictives recopiées des CV de docs/demo/v7 (personnes et employeurs inventés). Coordonnées omises :
// inutiles à la démonstration. Le métier et la région servent à préremplir le matching ; tout reste modifiable.
export const PROFILS_FICTIFS = {
  cv01: {
    prenom: "Camille", nom: "M.", titre: "Data engineer junior", metier: "Data engineer", ville: "Paris",
    region: "Île-de-France", contrat: "", secteur: "data", fichier: "CV01 · Data Engineer",
    formations: ["2025 · Master Ingénierie des données", "2023 · Licence Informatique"],
    experiences: ["2024-2025 · Alternance Data engineer · Société Hélios (Lyon)", "2023 · Stage Data analyst · Cabinet Orion"],
  },
  cv02: {
    prenom: "Sophie", nom: "B.", titre: "Infirmière diplômée d'État", metier: "Infirmière", ville: "",
    region: "", contrat: "", secteur: "sante", fichier: "CV02 · Infirmière",
    formations: ["2020 · Diplôme d'État d'infirmier (IFSI)", "AFGSU niveau 2"],
    experiences: ["2021-2025 · Infirmière · Centre hospitalier, service de gériatrie", "2020 · Infirmière intérimaire · Clinique des Lilas"],
  },
  cv03: {
    prenom: "Camille", nom: "E.", titre: "Assistant comptable", metier: "Assistant comptable", ville: "",
    region: "", contrat: "", secteur: "finance", fichier: "CV03 · Assistant comptable",
    formations: ["2024 · BTS Comptabilité et gestion", "2022 · Bac professionnel Assistance à la gestion des organisations", "2025 · Certification Tosa Excel"],
    experiences: ["2024-2026 · Assistant comptable · Atelier Boréal", "2022-2024 · Aide comptable · Maison Azur"],
  },
  cv04: {
    prenom: "Karim", nom: "L.", titre: "Chauffeur livreur", metier: "Chauffeur livreur", ville: "Lyon",
    region: "Auvergne-Rhône-Alpes", contrat: "", secteur: "transport", fichier: "CV04 · Chauffeur-livreur",
    formations: ["Permis B et permis C", "FIMO marchandises", "CACES R489 catégorie 3"],
    experiences: ["2021-2026 · Chauffeur livreur · Transports Exemple SARL, Lyon", "2019-2021 · Préparateur de commandes · Entrepôt Fictif, Vénissieux"],
  },
};
const CHAMPS_IDENTITE = ["prenom", "nom", "titre", "metier", "ville", "region", "contrat", "formations", "experiences"];

export const STATUTS_CANDIDATURE = {
  envoyee: "Candidature envoyée",
  attente: "En attente de réponse",
  entretien: "Entretien",
  refusee: "Refusée",
  acceptee: "Acceptée",
};

// ── Lecture et écriture ──
let persistant = true;          // faux si le navigateur refuse le stockage local : la démonstration reste en mémoire
let memoire = null;

const vide = () => ({ version: 1, actif: PROFIL_DEFAUT, profils: {} });
const entreeVide = () => ({ identite: {}, competences: [], competences_source: null, metier_cv: null,
  favoris: [], candidatures: [], recommandations: null, rev: 0 });

function valide(e) {
  return e && e.version === 1 && typeof e.actif === "string" && e.profils && typeof e.profils === "object";
}

function lire() {
  if (memoire) return memoire;
  let brut = null;
  try { brut = window.localStorage.getItem(CLE); } catch { persistant = false; }
  let e = null;
  if (brut) { try { e = JSON.parse(brut); } catch { e = null; } }
  memoire = valide(e) && PROFILS_FICTIFS[e.actif] ? e : vide();   // contenu illisible : repart d'un état vide
  return memoire;
}

function ecrire() {
  if (persistant) {
    try { window.localStorage.setItem(CLE, JSON.stringify(memoire)); } catch { persistant = false; }
  }
  window.dispatchEvent(new CustomEvent("wr-demo"));
  majCompteurs();
}

function entree(code) {
  const e = lire();
  if (!e.profils[code]) e.profils[code] = entreeVide();
  return e.profils[code];
}

// Autre onglet du même navigateur : relecture du stockage local à sa prochaine utilisation.
window.addEventListener("storage", (e) => { if (e.key === CLE || e.key === null) { memoire = null; majCompteurs(); } });

export const stockagePersistant = () => { lire(); return persistant; };
export const codeActif = () => lire().actif;

/** Profil actif complet : identité fictive du CV, modifiée par les saisies enregistrées. */
export function profil(code = codeActif()) {
  const base = PROFILS_FICTIFS[code];
  const e = entree(code);
  return { code, ...base, ...e.identite, base, competences: e.competences, competences_source: e.competences_source,
    metier_cv: e.metier_cv, favoris: e.favoris, candidatures: e.candidatures, recommandations: e.recommandations,
    rev: e.rev, modifie: Object.keys(e.identite).length > 0 };
}

export function activer(code) {
  if (!PROFILS_FICTIFS[code]) return;
  lire().actif = code;
  ecrire();
}

export function modifierIdentite(valeurs, code = codeActif()) {
  const e = entree(code);
  const base = PROFILS_FICTIFS[code];
  for (const k of CHAMPS_IDENTITE) {
    if (!(k in valeurs)) continue;
    const v = valeurs[k];
    if (JSON.stringify(v) === JSON.stringify(base[k])) delete e.identite[k]; else e.identite[k] = v;
  }
  e.rev += 1;
  ecrire();
}

/** Compétences du profil : paires [identifiant V7, libellé]. source = "cv" (extraction V7) ou "modifiee". */
export function definirCompetences(paires, source, code = codeActif()) {
  const e = entree(code);
  e.competences = [...new Map(paires).entries()];
  e.competences_source = source;
  e.rev += 1;
  ecrire();
}

export function reinitialiserProfil(code = codeActif()) {
  lire().profils[code] = entreeVide();
  ecrire();
}

export function reinitialiserTout() {
  memoire = vide();
  if (persistant) { try { window.localStorage.removeItem(CLE); } catch { persistant = false; } }
  window.dispatchEvent(new CustomEvent("wr-demo"));
  majCompteurs();
}

// ── Extraction V7 du CV fictif (même parcours qu'un CV importé) ──
const extractionsEnCours = new Map();
export function extraireCompetencesCv(code = codeActif()) {
  if (extractionsEnCours.has(code)) return extractionsEnCours.get(code);
  const p = (async () => {
    const liste = await api.cvDemo();
    const cv = liste.find((c) => c.code === code);
    if (!cv) throw new Error("CV fictif introuvable dans l'API.");
    const contenu = await api.fichierCvDemo(code);
    return api.analyserCvV7(contenu, cv.format);
  })().finally(() => extractionsEnCours.delete(code));
  extractionsEnCours.set(code, p);
  return p;
}

/** Initialise les compétences d'un profil par l'extraction V7 si elles n'ont jamais été définies. */
export async function assurerCompetences(code = codeActif()) {
  const e = entree(code);
  if (e.competences_source) return { deja: true };
  const r = await extraireCompetencesCv(code);
  const e2 = entree(code);
  if (e2.competences_source) return { deja: true };
  e2.metier_cv = r.metiers_proposes[0] ? { libelle: r.metiers_proposes[0].libelle, code_rome: r.metiers_proposes[0].code_rome } : null;
  definirCompetences(r.competences.map((c) => [c.skill_id, c.libelle]), "cv", code);
  return { deja: false, resultat: r };
}

// ── Favoris ──
export function resumeOffre(o) {
  return { id_offre: o.id_offre, titre: o.titre || "Intitulé non renseigné", entreprise: o.entreprise || "",
    lieu: [o.ville, o.region].filter(Boolean).join(", "), contrat: o.contrat || "", source: o.source || "", statut: o.statut || "" };
}
export const estFavori = (id) => entree(codeActif()).favoris.some((f) => f.id_offre === id);
export function basculerFavori(resume) {
  const e = entree(codeActif());
  const i = e.favoris.findIndex((f) => f.id_offre === resume.id_offre);
  if (i >= 0) e.favoris.splice(i, 1); else e.favoris.unshift({ ...resume, ajoute: new Date().toISOString() });
  ecrire();
  return i < 0;
}
export function supprimerFavori(id) {
  const e = entree(codeActif());
  e.favoris = e.favoris.filter((f) => f.id_offre !== id);
  ecrire();
}

// ── Candidatures simulées ──
export const candidature = (id) => entree(codeActif()).candidatures.find((c) => c.id_offre === id) || null;
export function ajouterCandidature(resume) {
  const e = entree(codeActif());
  if (e.candidatures.some((c) => c.id_offre === resume.id_offre)) return false;
  const maintenant = new Date().toISOString();
  e.candidatures.unshift({ ...resume, statut_suivi: "envoyee", note: "", creee: maintenant, modifiee: maintenant });
  ecrire();
  return true;
}
export function modifierCandidature(id, modif) {
  const c = entree(codeActif()).candidatures.find((x) => x.id_offre === id);
  if (!c) return;
  if (modif.statut_suivi && STATUTS_CANDIDATURE[modif.statut_suivi]) c.statut_suivi = modif.statut_suivi;
  if (typeof modif.note === "string") c.note = modif.note.slice(0, 500);
  c.modifiee = new Date().toISOString();
  ecrire();
}
export function supprimerCandidature(id) {
  const e = entree(codeActif());
  e.candidatures = e.candidatures.filter((c) => c.id_offre !== id);
  ecrire();
}

// ── Dernières recommandations (réponse de l'API résumée, jamais recalculée) ──
export function enregistrerRecommandations(r, moteur) {
  const e = entree(codeActif());
  e.recommandations = {
    date: new Date().toISOString(), moteur, offres_examinees: r.offres_examinees,
    items: r.recommandations.map((x) => ({ ...resumeOffre(x.offre), rang: x.rang, score: x.score_ajuste })),
  };
  ecrire();
}

// ── Compteurs de la navigation (favoris, candidatures) ──
export function compteurs() {
  const e = entree(codeActif());
  return { favoris: e.favoris.length, candidatures: e.candidatures.length };
}
export function majCompteurs() {
  const n = compteurs();
  for (const el of document.querySelectorAll("[data-compteur]")) {
    const v = n[el.dataset.compteur];
    el.textContent = v ? String(v) : "";
    el.hidden = !v;
  }
}

export const initiales = (p) => `${(p.prenom || "?")[0] || ""}${(p.nom || "")[0] || ""}`.toUpperCase();
export const nomAffiche = (p) => [p.prenom, p.nom].filter(Boolean).join(" ") || "Profil fictif";
