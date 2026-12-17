// Écran 07 bis — Fiche métier (#/metiers/{code}), nouvelle route. Lit GET /api/metiers-rome/{code_rome}.
// La fiche est consultable même sans annonce associée. Les compétences génériques ROME et les compétences détectées
// dans les annonces restent dans deux blocs séparés (titres, couleurs et puces différents).
import { html, monter, nombre, pourcentage } from "../dom.js";
import { api, parLots } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { zoneChargement, messageErreurApi, message, puces, mentionSource, icone, carteOffre, kpi, barres } from "../composants.js";

const LIMITE = 12;

function blocListe(titre, liste, sens = "rome") {
  if (!liste || !liste.length) return "";
  return html`<div class="pile-s"><h3>${titre} <span class="petit texte-2">· ${nombre(liste.length)} au total</span></h3>
    ${puces(liste.slice(0, LIMITE), sens)}
    ${liste.length > LIMITE ? html`<details><summary class="petit">Voir les ${nombre(liste.length - LIMITE)} autres</summary>${puces(liste.slice(LIMITE), sens)}</details>` : ""}</div>`;
}

export async function afficher(ctx) {
  const code = ctx.params[0].toUpperCase();
  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: "#/metiers", fil: [["Explorer", null], ["Métiers & compétences", "#/metiers"], ["Fiche métier"]] },
    html`<div id="fiche" class="pile">${zoneChargement("Chargement de la fiche métier…", "liste", 8)}</div>`));
  const zone = document.getElementById("fiche");
  let f;
  try { f = await api.ficheRome(code); } catch (e) {
    if (!ctx.actuelle()) return "Fiche métier";
    monter(zone, html`<p><a href="#/metiers">${icone("retour", 16)} Retour à Métiers & compétences</a></p><h1>Fiche métier ${code}</h1>
      ${e.statut === 404 || e.statut === 422 ? message({ type: "vide", titre: "Fiche introuvable", texte: `Aucune fiche du référentiel ROME v62 ne porte le code ${code}. Vérifiez le code ou cherchez le métier par son intitulé.` }) : messageErreurApi(e)}`);
    return "Fiche métier introuvable";
  }
  if (!ctx.actuelle()) return "Fiche métier";

  monter(zone, html`
    <p><a href="#/metiers">${icone("retour", 16)} Retour à Métiers & compétences</a></p>
    <header class="pile-s"><span class="surtitre">Référentiel ROME · fiche métier</span>
      <h1>${f.libelle_rome}</h1>
      <p class="intro">Code <strong>${f.code_rome}</strong>${f.domaine_professionnel ? ` · ${f.domaine_professionnel}` : ""} · ROME v${f.version_rome}</p>
      <div class="ligne"><a class="bouton bouton-primaire" href="#/offres?code_rome=${f.code_rome}" id="lien-annonces">Voir les annonces liées</a>
        <a class="bouton bouton-secondaire" href="#/matching?metier=${encodeURIComponent(f.libelle_rome.slice(0, 100))}">Comparer avec mon profil</a></div>
    </header>
    ${message({ type: "info", titre: "Une fiche décrit un métier en général", texte: f.avertissement })}
    <section aria-labelledby="t-offres" class="pile"><h2 id="t-offres">Offres associées</h2><div id="zone-offres">${zoneChargement("Comptage des annonces liées…", "kpi", 2)}</div></section>
    <div class="grille-2">
      <section class="carte pile-s" aria-labelledby="t-def"><h2 id="t-def">Définition</h2>
        ${f.definition ? html`<p class="pre-ligne">${f.definition}</p>` : message({ type: "vide", titre: "Définition non renseignée", texte: "Le référentiel ne fournit pas de définition pour cette fiche." })}</section>
      <section class="carte pile-s" aria-labelledby="t-acces"><h2 id="t-acces">Accès au métier</h2>
        ${f.acces_metier ? html`<p class="pre-ligne">${f.acces_metier}</p>` : message({ type: "vide", titre: "Non renseigné", texte: "Le référentiel ne précise pas les conditions d'accès." })}
        ${f.contexte_travail && f.contexte_travail.length ? html`<h3>Contextes de travail</h3>${puces(f.contexte_travail, "referentiel", { max: 10 })}` : ""}</section>
    </div>
    <div class="colonnes-competences">
      <section class="carte pile bloc-rome" aria-labelledby="t-rome"><div class="carte-entete"><h2 id="t-rome">Compétences génériques</h2>
        <p>Issues de la fiche ROME, valables pour tout le métier. Ce ne sont pas des compétences trouvées dans les annonces.</p></div>
        ${blocListe("Savoir-faire cœur de métier", f.savoir_faire_coeur_metier)}
        ${blocListe("Savoir-faire", f.savoir_faire)}
        ${blocListe("Savoirs", f.savoirs)}
        ${blocListe("Savoir-être professionnels", f.savoir_etre)}
        ${![f.savoir_faire, f.savoirs, f.savoir_etre].some((l) => l && l.length) ? message({ type: "vide", titre: "Aucune compétence renseignée", texte: "Le référentiel ne liste pas de compétences pour cette fiche." }) : ""}
        ${mentionSource({ source: "référentiel ROME (France Travail)", perimetre: `version ${f.version_rome}`, limite: null })}</section>
      <section class="carte pile bloc-detectees" aria-labelledby="t-det"><div class="carte-entete"><h2 id="t-det">Compétences détectées dans les annonces liées</h2>
        <p>Ce que les annonces rattachées à ce code écrivent réellement, repéré par le dictionnaire WORKREPÈRE.</p></div>
        <div id="zone-detectees">${zoneChargement("En attente du comptage des annonces…", "liste", 4)}</div></section>
    </div>
    <section class="carte pile" aria-labelledby="t-app"><div class="carte-entete"><h2 id="t-app">Appellations</h2><p>Intitulés d'emploi rattachés à cette fiche par le référentiel ROME</p></div>
      <div id="zone-appellations">${zoneChargement("Chargement des appellations…", "liste", 2)}</div></section>
    <section class="carte pile" aria-labelledby="t-mob"><div class="carte-entete"><h2 id="t-mob">Mobilités professionnelles</h2><p>Métiers proches, selon le référentiel ROME. Chaque métier ouvre sa fiche.</p></div>
      <div id="zone-mobilites">${f.mobilites && f.mobilites.length ? zoneChargement("Chargement des métiers proches…", "liste", 3) : message({ type: "vide", titre: "Aucune mobilité renseignée", texte: "Le référentiel ne propose pas de métier proche pour cette fiche." })}</div></section>
    <p class="mention-source">Source : référentiel ROME v${f.version_rome} (France Travail). Le rattachement des annonces à un code ROME est partiel : la plupart des annonces n'en ont pas.</p>`);

  chargerOffres(ctx, f);
  chargerAppellations(ctx, f);
  chargerMobilites(ctx, f);
  return f.libelle_rome;
}

async function chargerOffres(ctx, f) {
  const zone = document.getElementById("zone-offres");
  let total, actives, page, origine;
  try {
    let cat;
    [total, actives, page, cat] = await Promise.all([
      api.compter({ code_rome: f.code_rome }), api.compter({ code_rome: f.code_rome, statut: "active" }),
      api.offres({ code_rome: f.code_rome, taille: 5, page: 1 }, null),
      api.catalogueRome({ q: f.code_rome, taille: 1 }, null),
    ]);
    origine = (cat.metiers || []).find((m) => m.code_rome === f.code_rome) || null;
  } catch (e) {
    if (ctx.actuelle()) { monter(zone, messageErreurApi(e)); monter(document.getElementById("zone-detectees"), ""); }
    return;
  }
  if (!ctx.actuelle()) return;
  const lien = document.getElementById("lien-annonces");
  if (lien) lien.textContent = total ? `Voir les ${nombre(total)} annonces liées` : "Aucune annonce liée";
  if (!total) {
    monter(zone, message({ type: "vide", titre: "Aucune annonce rattachée à ce métier", texte: "La fiche reste consultable : le corpus ne contient simplement pas d'annonce avec ce code ROME (natif ou estimé)." }));
    monter(document.getElementById("zone-detectees"), message({ type: "vide", titre: "Sans objet", texte: "Aucune annonce liée : aucune compétence détectée à présenter." }));
    return;
  }
  monter(zone, html`<div class="grille-kpi">
      ${kpi({ libelle: "Annonces liées", valeur: nombre(total), mention: mentionSource({ source: "GET /api/offres", perimetre: "code ROME natif ou estimé", limite: null }) })}
      ${kpi({ libelle: "Actives à la date source", valeur: nombre(actives), mention: mentionSource({ source: "statut observé par source", perimetre: pourcentage(actives, total) + " des annonces liées", limite: null }) })}
    </div>
    ${origine ? html`<p class="petit">Dont <strong>${nombre(origine.offres_natives)}</strong> avec un code fourni par la source (natif) et <strong>${nombre(origine.offres_deduites)}</strong> avec un code déduit.</p>` : ""}
    ${origine && origine.offres_deduites ? message({ type: "attention", titre: "Des rattachements sont déduits", texte: "Les codes déduits sont estimés à partir du métier indiqué par la source : ce ne sont pas des attributions du recruteur et ils ne sont pas tous exacts. La fiche de chaque offre précise son origine." }) : ""}
    <h3>Dernières annonces</h3>
    <div class="liste-offres">${page.offres.map((o) => carteOffre(o, { lienFiche: `#/offres/${encodeURIComponent(o.id_offre)}` }))}</div>
    <p><a href="#/offres?code_rome=${f.code_rome}">Toutes les annonces liées →</a></p>`);
  chargerDetectees(ctx, f, total);
}

async function chargerDetectees(ctx, f, total) {
  const zone = document.getElementById("zone-detectees");
  monter(zone, html`<p class="petit texte-2">Agrégat non servi directement par l'API : il est obtenu par un comptage par compétence (une requête légère par compétence suivie).</p>
    <button type="button" class="bouton bouton-secondaire" id="calculer-detectees">Calculer les compétences détectées</button>`);
  document.getElementById("calculer-detectees").addEventListener("click", async () => {
    let ref;
    try { ref = await api.referentiels(); } catch (e) { monter(zone, messageErreurApi(e)); return; }
    monter(zone, zoneChargement("Comptage en cours…", "liste", 5));
    const res = await parLots(ref.competences.map((c) => () => api.compter({ code_rome: f.code_rome, competence: c })), 4);
    if (!ctx.actuelle()) return;
    if (res.some((r) => !r.ok)) { monter(zone, messageErreurApi(res.find((r) => !r.ok).erreur)); return; }
    const items = ref.competences.map((c, i) => ({ valeur: c, offres: res[i].valeur })).filter((i) => i.offres > 0).sort((a, b) => b.offres - a.offres);
    if (!items.length) { monter(zone, message({ type: "vide", titre: "Aucune compétence détectée", texte: "Les annonces liées ne contiennent aucune compétence du dictionnaire WORKREPÈRE." })); return; }
    monter(zone, html`${barres({ titreTableau: `Compétences détectées dans les annonces liées à ${f.code_rome}`, colonnes: ["Compétence", "Annonces", "Part"], items: items.slice(0, 8), denominateur: total, libelleDenominateur: "part de toutes les annonces liées" })}
      ${mentionSource({ source: "GET /api/offres (comptages)", perimetre: `sur ${nombre(total)} annonces liées, avec ou sans compétence détectée`, limite: null })}`);
  });
}

async function chargerAppellations(ctx, f) {
  const zone = document.getElementById("zone-appellations");
  let a;
  try { a = await api.appellations(f.code_rome); } catch (e) { if (ctx.actuelle()) monter(zone, messageErreurApi(e)); return; }
  if (!ctx.actuelle()) return;
  monter(zone, a.total ? html`${blocListe("Intitulés", a.appellations, "referentiel")}<p class="petit texte-2">${a.avertissement}</p>`
    : message({ type: "vide", titre: "Aucune appellation", texte: "Le référentiel ne rattache aucun intitulé d'emploi à cette fiche." }));
}

async function chargerMobilites(ctx, f) {
  if (!f.mobilites || !f.mobilites.length) return;
  const res = await parLots(f.mobilites.map((c) => () => api.ficheRome(c)), 4);
  if (!ctx.actuelle()) return;
  monter(document.getElementById("zone-mobilites"), html`<ul class="mobilites">${f.mobilites.map((c, i) => html`<li><a href="#/metiers/${c}"><span class="code">${c}</span><span>${res[i].ok ? res[i].valeur.libelle_rome : "Intitulé indisponible"}</span></a></li>`)}</ul>`);
}
