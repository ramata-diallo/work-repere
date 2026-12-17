// WORKREPÈRE — composants de base (lot 2) et composants analytiques partagés (candidat, explorer, employeur).
import { html, constant, nombre, pourcentage, idUnique } from "./dom.js";
import { SOURCES, STATUTS, codeStatut, nomSource, MENTION_CORPUS } from "./libelles.js";

// ── Icônes (SVG statiques du site, décoratives) ──
const ICONES = {
  accueil: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  recherche: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  cible: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="0.5"/>',
  coeur: '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
  dossier: '<path d="M4 6h6l2 2h8v10a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/>',
  metier: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>',
  carte: '<path d="M9 4l-6 3v13l6-3 6 3 6-3V4l-6 3z"/><path d="M9 4v13M15 7v13"/>',
  graphique: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  personne: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-7 8-7s8 3 8 7"/>',
  reglages: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>',
  explorer: '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>',
  plus: '<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/>',
  externe: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  retour: '<path d="M15 18l-6-6 6-6"/>',
  fleche: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  document: '<path d="M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v4h4M8 12h8M8 16h6"/>',
};
export const icone = (nom, taille = 18) => constant(
  `<svg width="${taille}" height="${taille}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONES[nom] || ""}</svg>`);

// ── Badges ──
export function badgeStatut(phraseOuCode) {
  const code = STATUTS[phraseOuCode] ? phraseOuCode : codeStatut(phraseOuCode);
  const s = STATUTS[code];
  return html`<span class="badge ${s.classe}" title="${s.detail}">${s.libelle}<span class="visuellement-cache"> (${s.detail})</span></span>`;
}
export const badgeSource = (source) => html`<span class="badge badge-source" data-source="${source}">${nomSource(source)}</span>`;
export const badgeContrat = (contrat) => (contrat ? html`<span class="badge badge-contrat">${contrat}</span>` : "");
export function badgeFonction(type) {
  const t = { demo: ["badge-demo", "Démo"], bientot: ["badge-bientot", "Bientôt"], exemple: ["badge-exemple", "Exemple"] }[type];
  return html`<span class="badge badge-sans-point ${t[0]}">${t[1]}</span>`;
}
/** Origine ROME d'une offre : natif (fourni par la source), déduit (correspondance estimée) ou absent. */
export function origineRome(offre) {
  if (offre.code_rome) return { type: "natif", code: offre.code_rome, libelle: offre.metier_rome };
  if (offre.code_rome_enrichi) return { type: "deduit", code: offre.code_rome_enrichi, libelle: offre.metier_rome_enrichi };
  return { type: "aucun" };
}
export function badgeRome(offre) {
  const o = origineRome(offre);
  if (o.type === "natif") return html`<span class="badge badge-rome-natif">ROME natif</span>`;
  if (o.type === "deduit") return html`<span class="badge badge-rome-deduit">ROME estimé</span>`;
  return html`<span class="badge badge-rome-aucun">Sans code ROME</span>`;
}

// ── Puces compétence : 4 sens ──
const SENS = {
  detectee: ["puce-detectee", "", "détectée dans l'annonce"],
  rome: ["puce-rome", "", "compétence générique ROME"],
  referentiel: ["puce-rome", "", ""],             // appellations, contextes : informations du référentiel, pas des compétences
  acquise: ["puce-acquise", "✓", "indiquée dans votre profil"],
  a_acquerir: ["puce-a-acquerir", "+", "citée par l'annonce, absente de votre profil"],
};
export function puces(liste, sens, { max = Infinity } = {}) {
  const [classe, symbole, lu] = SENS[sens];
  const visibles = liste.slice(0, max);
  const reste = liste.length - visibles.length;
  return html`<ul class="puces">${visibles.map((c) => html`<li class="puce ${classe}">${symbole ? html`<span class="icone" aria-hidden="true">${symbole}</span>` : ""}${c}${lu ? html`<span class="visuellement-cache"> (${lu})</span>` : ""}</li>`)}${reste > 0 ? html`<li class="puce ${classe}">+ ${reste} autres</li>` : ""}</ul>`;
}

// ── Mention de source : sous chaque chiffre ──
export function mentionSource({ source = "API WORKREPÈRE", perimetre = null, limite = MENTION_CORPUS } = {}) {
  return html`<p class="mention-source"><strong>Source :</strong> ${source}${perimetre ? html` · ${perimetre}` : ""}${limite ? html`. ${limite}` : ""}</p>`;
}

// ── Messages ──
export function message({ type = "info", titre, texte = "", actions = "", role = null }) {
  const symbole = { info: "i", attention: "!", erreur: "!", vide: "–", demo: "D" }[type] || "i";
  const r = role || (type === "erreur" ? "alert" : null);
  return html`<div class="message message-${type}" ${r ? constant(`role="${r}"`) : ""}><span class="message-icone" aria-hidden="true">${symbole}</span><div class="pile-s"><strong>${titre}</strong>${texte ? html`<p>${texte}</p>` : ""}${actions ? html`<div class="ligne">${actions}</div>` : ""}</div></div>`;
}
export function messageErreurApi(erreur, { reessayer = null } = {}) {
  if (erreur && erreur.reseau) {
    return message({ type: "erreur", titre: "Données indisponibles", texte: `${erreur.message} Vérifiez que l'API est lancée (lancer_site.ps1), puis réessayez. Aucune donnée de remplacement n'est affichée.`,
      actions: reessayer ? html`<button type="button" class="bouton bouton-secondaire" data-action="${reessayer}">Réessayer</button>` : "" });
  }
  const details = erreur && erreur.erreurs && erreur.erreurs.length
    ? html`<ul class="petit">${erreur.erreurs.map((e) => html`<li>${e.champ ? `${e.champ} : ` : ""}${e.message}</li>`)}</ul>` : "";
  return html`${message({ type: "erreur", titre: erreur && erreur.statut === 404 ? "Introuvable" : "La demande n'a pas abouti", texte: erreur ? erreur.message : "Erreur inconnue.",
    actions: reessayer ? html`<button type="button" class="bouton bouton-secondaire" data-action="${reessayer}">Réessayer</button>` : "" })}${details}`;
}

// ── Squelette (chargement) ──
export function squelette(forme = "liste", n = 4) {
  const lignes = forme === "cartes" ? Array.from({ length: n }, () => html`<span class="carte"></span>`)
    : forme === "kpi" ? Array.from({ length: n }, () => html`<span class="grand"></span>`)
      : Array.from({ length: n }, (_, i) => html`<span style="width:${constant(String(90 - (i % 3) * 18))}%"></span>`);
  return html`<div class="squelette" aria-hidden="true">${lignes}</div>`;
}
export const zoneChargement = (texte = "Chargement des données…", forme = "liste", n = 4) =>
  html`<div aria-busy="true"><p class="visuellement-cache" role="status">${texte}</p>${squelette(forme, n)}</div>`;

// ── KPI ──
export function kpi({ libelle, valeur, mention = null, accent = false, etiquette = null }) {
  return html`<div class="carte kpi${accent ? " kpi-accent" : ""}"><div class="ligne-entre"><span class="kpi-libelle">${libelle}</span>${etiquette || ""}</div><span class="kpi-valeur">${valeur}</span>${mention || ""}</div>`;
}

// ── Barres horizontales + tableau « Voir les données » ──
export function barres({ titreTableau, colonnes = ["Valeur", "Annonces", "Part"], items, denominateur = null, couleur = "", max = null, libelleDenominateur = "" }) {
  const plusGrand = max || Math.max(1, ...items.map((i) => i.offres));
  const idT = idUnique("tableau");
  return html`
    <ul class="barres ${couleur}" aria-hidden="true">${items.map((i) => html`
      <li><span class="barre-libelle">${i.libelle ?? i.valeur}</span>
        <span class="barre-piste"><span class="barre-remplie" style="width:${constant(String(Math.max(1.5, (100 * i.offres) / plusGrand).toFixed(1)))}%;${i.couleur ? constant(`background:${i.couleur}`) : ""}"></span></span>
        <span class="barre-valeur">${denominateur ? pourcentage(i.offres, denominateur) : nombre(i.offres)}</span></li>`)}
    </ul>
    <details class="donnees"><summary>Voir les données</summary>
      <div class="tableau-boite" tabindex="0" role="region" aria-label="Tableau défilant"><table class="tableau" id="${idT}"><caption>${titreTableau}${libelleDenominateur ? html` (${libelleDenominateur})` : ""}</caption>
        <thead><tr><th scope="col">${colonnes[0]}</th><th scope="col" class="nombre">${colonnes[1]}</th>${denominateur ? html`<th scope="col" class="nombre">${colonnes[2]}</th>` : ""}</tr></thead>
        <tbody>${items.map((i) => html`<tr><th scope="row">${i.libelle ?? i.valeur}</th><td class="nombre">${nombre(i.offres)}</td>${denominateur ? html`<td class="nombre">${pourcentage(i.offres, denominateur)}</td>` : ""}</tr>`)}</tbody>
      </table></div></details>`;
}

// ── Pagination serveur ──
export function pagination({ page, pages, lien, libelle = "Pagination des résultats" }) {
  if (pages <= 1) return "";
  const numeros = new Set([1, pages, page - 1, page, page + 1].filter((p) => p >= 1 && p <= pages));
  const liste = [...numeros].sort((a, b) => a - b);
  const items = [];
  items.push(page > 1 ? html`<li><a href="${lien(page - 1)}" rel="prev">← Précédentes</a></li>` : html`<li><span class="desactive" aria-hidden="true">← Précédentes</span></li>`);
  liste.forEach((p, i) => {
    if (i > 0 && p - liste[i - 1] > 1) items.push(html`<li><span aria-hidden="true">…</span></li>`);
    items.push(p === page ? html`<li><a href="${lien(p)}" aria-current="page"><span class="visuellement-cache">Page </span>${p}</a></li>`
      : html`<li><a href="${lien(p)}"><span class="visuellement-cache">Page </span>${p}</a></li>`);
  });
  items.push(page < pages ? html`<li><a href="${lien(page + 1)}" rel="next">Suivantes →</a></li>` : html`<li><span class="desactive" aria-hidden="true">Suivantes →</span></li>`);
  return html`<nav class="pagination" aria-label="${libelle}"><ul>${items}</ul></nav>`;
}

// ── Carte offre (liste de recherche) ──
export function carteOffre(o, { lienFiche, apercu = false, selectionnee = false, actions = "" } = {}) {
  const lieu = [o.ville, o.departement ? `(${o.departement})` : null].filter(Boolean).join(" ");
  const n = (o.competences || []).length;
  return html`<article class="carte-offre${selectionnee ? " selectionnee" : ""}" aria-labelledby="t-${o.id_offre}">
    <div class="ligne">${badgeContrat(o.contrat)}${badgeSource(o.source)}${badgeStatut(o.statut)}</div>
    <h3 id="t-${o.id_offre}"><a href="${lienFiche}">${o.titre || "Intitulé non renseigné"}</a></h3>
    <p class="texte-2 petit">${o.entreprise || "Employeur non renseigné"}${lieu || o.region ? html` · ${[lieu, o.region].filter(Boolean).join(", ")}` : ""}</p>
    <div class="ligne-entre"><span class="petit texte-2">${n ? `${n} compétence${n > 1 ? "s" : ""} détectée${n > 1 ? "s" : ""}` : "Aucune compétence détectée"}</span>
      <span class="ligne">${actions}${apercu ? html`<button type="button" class="bouton bouton-discret" data-apercu="${o.id_offre}" aria-pressed="${selectionnee ? "true" : "false"}">Aperçu<span class="visuellement-cache"> de ${o.titre || "l'offre"}</span></button>` : ""}</span></div>
  </article>`;
}

/** Libellé lisible d'une source pour un tableau de répartition (couleurs fixes par source). */
export const couleurSource = (s) => ({ choisir_service_public: "var(--wr-source-csp)", la_bonne_alternance: "var(--wr-source-lba)", region_idf: "var(--wr-source-idf)" })[s] || "var(--wr-texte-2)";
export { SOURCES };
