// Écran 03 — Rechercher un emploi (#/offres). Filtres, tri et pagination exécutés par l'API (GET /api/offres) :
// aucune récupération massive dans le navigateur. Les critères vivent dans l'adresse (#/offres?…) : retour arrière,
// partage du lien et conservation des critères pendant la navigation.
import { html, monter, nombre, idUnique, annoncer } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { carteOffre, zoneChargement, messageErreurApi, message, pagination, mentionSource, badgeStatut, badgeSource,
  badgeContrat, badgeRome, origineRome, icone } from "../composants.js";
import { SOURCES, STATUTS, MENTION_DISPONIBILITE } from "../libelles.js";
import { boutonFavori } from "../actions-offre.js";
import { lienOriginal } from "./offre.js";

const CHAMPS = ["q", "region", "departement", "contrat", "source", "statut", "competence", "code_rome"];
const TAILLE = 20;
const PAGE_MAX = 500;          // plafond de l'API
let derniere = "#/offres?statut=active";
export const lienRetourRecherche = () => derniere;

const lienPage = (crit, page) => {
  const p = new URLSearchParams();
  CHAMPS.forEach((c) => { if (crit[c]) p.set(c, crit[c]); });
  if (page > 1) p.set("page", page);
  return `#/offres?${p.toString()}`;
};

export async function afficher(ctx) {
  const crit = Object.fromEntries(CHAMPS.map((c) => [c, (ctx.query.get(c) || "").trim()]));
  const page = Math.min(PAGE_MAX, Math.max(1, parseInt(ctx.query.get("page"), 10) || 1));
  derniere = lienPage(crit, page);

  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: "#/offres", fil: [["Candidat", "#/candidat"], ["Rechercher un emploi"]] }, html`
    <header><span class="surtitre">Rechercher un emploi</span><h1>Trouvez votre prochain emploi.</h1>
      <p class="intro">Toutes les annonces recensées, filtrées par l'API. Le statut est celui observé à la date de chaque source, pas aujourd'hui.</p></header>
    <section class="carte" aria-labelledby="titre-criteres"><h2 id="titre-criteres" class="visuellement-cache">Critères de recherche</h2>
      <div id="zone-formulaire">${zoneChargement("Chargement des filtres…", "liste", 3)}</div></section>
    <div class="recherche-mise">
      <section class="resultats" aria-labelledby="titre-resultats"><div id="resultats">${zoneChargement("Recherche en cours…", "cartes", 4)}</div></section>
      <aside class="apercu" id="apercu" aria-label="Aperçu de l'offre sélectionnée">${message({ type: "vide", titre: "Aucune offre sélectionnée", texte: "Choisissez « Aperçu » sur une annonce, ou ouvrez sa fiche complète." })}</aside>
    </div>`));

  const contenu = document.getElementById("contenu");
  contenu.addEventListener("click", (e) => {
    const b = e.target.closest("[data-apercu]");
    if (b) { afficherApercu(ctx, b.dataset.apercu, b); return; }
    const r = e.target.closest("[data-action='recharger']");
    if (r) naviguerVers(lienPage(crit, page), true);
  });

  chargerFormulaire(ctx, crit);
  chargerResultats(ctx, crit, page);
  return "Rechercher un emploi";
}

function naviguerVers(lien, forcer = false) {
  if (window.location.hash === lien && forcer) window.dispatchEvent(new HashChangeEvent("hashchange"));
  else window.location.hash = lien;
}

async function chargerFormulaire(ctx, crit) {
  const zone = document.getElementById("zone-formulaire");
  let ref;
  try { ref = await api.referentiels(); } catch (e) {
    if (ctx.actuelle()) monter(zone, messageErreurApi(e, { reessayer: "recharger" }));
    return;
  }
  if (!ctx.actuelle()) return;
  const ids = Object.fromEntries(CHAMPS.map((c) => [c, idUnique(c)]));
  const option = (valeur, libelle, choisie) => html`<option value="${valeur}" ${choisie === valeur ? html`selected` : ""}>${libelle}</option>`;
  monter(zone, html`
    <form id="form-recherche" role="search" novalidate class="formulaire-recherche">
      <div class="champ champ-large"><label for="${ids.q}">Quoi ?</label>
        <input id="${ids.q}" name="q" type="search" value="${crit.q}" maxlength="100" placeholder="Intitulé, mot-clé" autocomplete="off" aria-describedby="${ids.q}-aide ${ids.q}-err">
        <span class="aide" id="${ids.q}-aide">Cherché dans l'intitulé de l'annonce, 2 caractères minimum.</span><span class="erreur" id="${ids.q}-err"></span></div>
      <div class="champ"><label for="${ids.region}">Région</label>
        <select id="${ids.region}" name="region">${option("", "Toutes les régions", crit.region)}${ref.regions.map((r) => option(r, r, crit.region))}</select></div>
      <div class="champ"><label for="${ids.departement}">Département</label>
        <input id="${ids.departement}" name="departement" value="${crit.departement}" inputmode="text" maxlength="3" placeholder="ex. 75, 2A, 974" aria-describedby="${ids.departement}-err">
        <span class="erreur" id="${ids.departement}-err"></span></div>
      <div class="champ"><label for="${ids.contrat}">Type de contrat</label>
        <select id="${ids.contrat}" name="contrat" aria-describedby="${ids.contrat}-aide">${option("", "Tous", crit.contrat)}${ref.contrats.map((c) => option(c, c, crit.contrat))}</select>
        <span class="aide" id="${ids.contrat}-aide">Connu pour une minorité d'annonces.</span></div>
      <div class="champ"><label for="${ids.source}">Source</label>
        <select id="${ids.source}" name="source">${option("", "Toutes les sources", crit.source)}${ref.sources.map((s) => option(s, SOURCES[s] ? SOURCES[s].nom : s, crit.source))}</select></div>
      <div class="champ"><label for="${ids.statut}">Statut à la date source</label>
        <select id="${ids.statut}" name="statut">${option("", "Tous les statuts", crit.statut)}${ref.statuts.map((s) => option(s, STATUTS[s] ? STATUTS[s].libelle : s, crit.statut))}</select></div>
      <div class="champ"><label for="${ids.competence}">Compétence détectée</label>
        <select id="${ids.competence}" name="competence">${option("", "Toutes", crit.competence)}${ref.competences.map((c) => option(c, c, crit.competence))}</select></div>
      <div class="champ"><label for="${ids.code_rome}">Code ROME</label>
        <input id="${ids.code_rome}" name="code_rome" value="${crit.code_rome}" maxlength="5" placeholder="ex. K1302" autocomplete="off" aria-describedby="${ids.code_rome}-aide ${ids.code_rome}-err">
        <span class="aide" id="${ids.code_rome}-aide">Natif ou estimé.</span><span class="erreur" id="${ids.code_rome}-err"></span></div>
      <div class="formulaire-actions">
        <button type="submit" class="bouton bouton-primaire">${icone("recherche")}Rechercher</button>
        <a class="bouton bouton-secondaire" href="#/offres">Réinitialiser</a>
        <span class="chip chip-sans-donnee" title="Aucune source ne fournit le salaire">Salaire · aucune source</span>
      </div>
    </form>`);

  const form = document.getElementById("form-recherche");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const donnees = Object.fromEntries(CHAMPS.map((c) => [c, (form.elements[c].value || "").trim()]));
    donnees.departement = donnees.departement.toUpperCase();
    donnees.code_rome = donnees.code_rome.toUpperCase();
    const erreurs = {
      q: donnees.q && donnees.q.length < 2 ? "Saisissez au moins 2 caractères." : "",
      departement: donnees.departement && !/^(0[1-9]|[1-8]\d|9[0-5]|2A|2B|97[1-6])$/.test(donnees.departement) ? "Code de département inconnu (ex. 01, 75, 2A, 974)." : "",
      code_rome: donnees.code_rome && !/^[A-N]\d{4}$/.test(donnees.code_rome) ? "Un code ROME s'écrit avec une lettre (A à N) et 4 chiffres, ex. K1302." : "",
    };
    let premier = null;
    for (const [nom, texte] of Object.entries(erreurs)) {
      const champ = form.elements[nom];
      champ.setAttribute("aria-invalid", texte ? "true" : "false");
      document.getElementById(`${champ.id}-err`).textContent = texte;
      if (texte && !premier) premier = champ;
    }
    if (premier) { premier.focus(); annoncer("Le formulaire contient une erreur."); return; }
    naviguerVers(lienPage(donnees, 1));
  });
}

async function chargerResultats(ctx, crit, page) {
  const zone = document.getElementById("resultats");
  const params = { ...Object.fromEntries(Object.entries(crit).filter(([, v]) => v)), page, taille: TAILLE };
  let r;
  try { r = await api.offres(params, "recherche"); } catch (e) {
    if (e.annulee || !ctx.actuelle()) return;
    monter(zone, messageErreurApi(e, { reessayer: "recharger" }));
    return;
  }
  if (!ctx.actuelle()) return;
  const pages = Math.min(PAGE_MAX, Math.ceil(r.total / TAILLE));
  const filtres = Object.entries(crit).filter(([, v]) => v);
  const titre = html`<h2 id="titre-resultats">${nombre(r.total)} annonce${r.total > 1 ? "s" : ""}${crit.statut === "active" ? " · actives à la date source" : ""}</h2>`;
  if (!r.total) {
    monter(zone, html`${titre}${message({ type: "vide", titre: "Aucune annonce ne correspond", texte: "Retirez un filtre ou élargissez la zone : le corpus ne couvre pas tout le marché.", actions: html`<a class="bouton bouton-secondaire" href="#/offres">Réinitialiser les filtres</a>` })}`);
    annoncer("Aucune annonce ne correspond à ces critères.");
    return;
  }
  monter(zone, html`
    <div class="ligne-entre">${titre}<span class="petit texte-2">Page ${page} sur ${nombre(pages)} · tri : plus récentes</span></div>
    ${filtres.length ? html`<p class="petit texte-2">Filtres : ${filtres.map(([k, v]) => `${k === "q" ? "texte" : k} = ${k === "statut" && STATUTS[v] ? STATUTS[v].libelle : v}`).join(" · ")}</p>` : ""}
    ${r.total > PAGE_MAX * TAILLE ? html`<p class="petit texte-2">Seules les ${nombre(PAGE_MAX * TAILLE)} premières annonces sont consultables page par page : affinez la recherche pour voir les autres.</p>` : ""}
    <div class="liste-offres">${r.offres.map((o) => carteOffre(o, { lienFiche: `#/offres/${encodeURIComponent(o.id_offre)}`, apercu: true, actions: boutonFavori(o, { compact: true }) }))}</div>
    ${pagination({ page, pages, lien: (p) => lienPage(crit, p) })}
    ${mentionSource({ source: "GET /api/offres", perimetre: "annonces recensées, filtres appliqués par le serveur" })}`);
  annoncer(`${nombre(r.total)} annonces trouvées, page ${page}.`);
}

async function afficherApercu(ctx, id, bouton) {
  const zone = document.getElementById("apercu");
  document.querySelectorAll("[data-apercu]").forEach((b) => b.setAttribute("aria-pressed", String(b === bouton)));
  monter(zone, zoneChargement("Chargement de l'aperçu…", "liste", 5));
  let o;
  try { o = await api.offre(id); } catch (e) {
    if (!e.annulee && ctx.actuelle()) monter(zone, messageErreurApi(e));
    return;
  }
  if (!ctx.actuelle()) return;
  const rome = origineRome(o);
  const lieu = [o.ville, o.departement ? `(${o.departement})` : null].filter(Boolean).join(" ");
  const original = lienOriginal(o);
  monter(zone, html`<div class="carte pile">
    <div class="ligne">${badgeContrat(o.contrat)}${badgeStatut(o.statut)}</div>
    <h2 id="apercu-titre" tabindex="-1">${o.titre || "Intitulé non renseigné"}</h2>
    <p class="texte-2">${o.entreprise || "Employeur non renseigné"}${lieu || o.region ? html` · ${[lieu, o.region].filter(Boolean).join(", ")}` : ""}</p>
    <div class="ligne"><a class="bouton bouton-primaire" href="#/offres/${encodeURIComponent(o.id_offre)}">Ouvrir la fiche complète</a>${original}${boutonFavori(o)}</div>
    <p class="petit texte-2">${MENTION_DISPONIBILITE}</p>
    <dl class="liste-def">
      <div><dt>Source</dt><dd>${badgeSource(o.source)}</dd></div>
      <div><dt>Contrat</dt><dd>${o.contrat || html`<span class="texte-2">Non renseigné</span>`}</dd></div>
      <div><dt>Niveau de diplôme</dt><dd>${o.niveau_diplome || html`<span class="texte-2">Non renseigné</span>`}</dd></div>
      <div><dt>Salaire</dt><dd><span class="texte-2">Information absente des sources</span></dd></div>
      <div><dt>Métier ROME</dt><dd>${badgeRome(o)} ${rome.code ? html`<a href="#/metiers/${rome.code}">${rome.code} · ${rome.libelle || "fiche métier"}</a>` : ""}</dd></div>
    </dl>
    ${(o.competences || []).length ? html`<p class="petit"><strong>${o.competences.length} compétence(s) détectée(s)</strong> dans l'annonce, distinctes des compétences génériques ROME.</p>` : ""}
  </div>`);
  document.getElementById("apercu-titre").focus({ preventScroll: false });
}
