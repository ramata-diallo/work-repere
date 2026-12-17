// Écran 04 — Mon matching (#/matching). Moteur enrichi V7.3.1 (POST /api/matching/v7) sélectionné par défaut,
// moteur standard V6 historique (POST /api/matching) au choix. Aucun poids, aucune formule ni règle de classement n'est recalculée
// ici : le front affiche seulement ce que l'API renvoie.
// Le formulaire part du profil de démonstration actif (demo.js : identité et compétences issues de l'extraction V7 du
// CV fictif) ; la sélection peut être enregistrée dans ce profil, stocké sur cet appareil seulement (aucun envoi ailleurs
// qu'à l'API locale).
import { html, monter, idUnique, annoncer, nombre } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { zoneChargement, messageErreurApi, message, puces, badgeStatut, badgeSource, badgeContrat } from "../composants.js";
import { CRITERES } from "../libelles.js";
import { profil as profilDemoActif, assurerCompetences, definirCompetences, enregistrerRecommandations, initiales, nomAffiche } from "../demo.js";
import { boutonFavori } from "../actions-offre.js";

let profilMemoire = null;      // critères conservés pendant la navigation dans l'onglet
let resultatMemoire = null;
let moteurMemoire = "v7";      // "v7" (enrichi V7.3.1, défaut de l'interface) ou "v6" (standard historique)
const competencesV7 = new Map(); // compétences V7 validées par le candidat : identifiant → libellé
let secteurMemoire = "data";     // secteur affiché dans le catalogue V7 (regroupement ergonomique)
let catalogueV7 = null;          // GET /api/v7/catalogue-competences (chargé une fois)
let profilsDemo = [];            // GET /api/v7/profils-demo : les 10 profils fictifs du banc de comparaison
let chargeDepuis = null;
let invaliderCourant = () => {}; // fonction d'invalidation du formulaire affiché         // « code:révision » du profil de démonstration repris dans le formulaire

// Reprend le profil de démonstration actif (métier, région, contrat, compétences) quand il a changé depuis la
// dernière reprise ; une saisie en cours sur le même profil n'est jamais écrasée.
function reprendreProfil() {
  const pa = profilDemoActif();
  const cle = `${pa.code}:${pa.rev}`;
  if (chargeDepuis === cle) return false;
  chargeDepuis = cle;
  profilMemoire = { metier: pa.metier || "", region: pa.region || "", contrat: pa.contrat || "", competences: [] };
  resultatMemoire = null;
  competencesV7.clear();
  for (const [sid, lib] of pa.competences) competencesV7.set(sid, lib);
  secteurMemoire = pa.secteur || secteurMemoire;
  moteurMemoire = "v7";
  return true;
}

function blocProfil() {
  const pa = profilDemoActif();
  const etatCv = pa.competences_source === "cv" ? "CV analysé par l'extraction V7" : pa.competences_source === "modifiee" ? "Compétences modifiées par vous" : "Analyse du CV en cours…";
  return html`<section class="carte profil-matching" aria-labelledby="t-profil-m">
    <span class="avatar avatar-grand" aria-hidden="true">${initiales(pa)}</span>
    <div class="pile-s"><h2 id="t-profil-m" class="profil-nom">${nomAffiche(pa)}</h2><p class="texte-2">${[pa.titre, pa.ville || pa.region].filter(Boolean).join(" · ")}</p>
      <span class="badge badge-sans-point badge-demo">Profil de démonstration</span></div>
    <div class="pile-s profil-cv"><span>${pa.fichier}</span><span class="petit" id="m-profil-etat">${etatCv} · ${pa.competences.length} compétence${pa.competences.length > 1 ? "s" : ""}</span></div>
    <div class="ligne"><button type="button" class="bouton bouton-secondaire" id="m-enregistrer-profil">Enregistrer ma sélection dans mon profil</button>
      <a class="bouton bouton-secondaire" href="#/candidat/profil">Changer de profil</a></div>
  </section>`;
}

export async function afficher(ctx) {
  const metier = ctx.query.get("metier")?.slice(0, 100);
  reprendreProfil();
  if (metier && metier !== profilMemoire?.metier) {
    profilMemoire = { ...profilMemoire, metier };
    resultatMemoire = null;
  }
  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: "#/matching", fil: [["Candidat", "#/candidat"], ["Mon matching"]] }, html`
    <header><span class="surtitre">Mon matching</span><h1>Quelles offres vous <span class="accent">correspondent</span> ?</h1>
      <p class="intro">Ajustez vos compétences pour trouver les offres qui vous correspondent. Le formulaire part de votre profil ; cochez les conditions indispensables. Moteur enrichi V7.3.1 par défaut ; le moteur standard V6 reste disponible.</p></header>
    <div id="zone-profil">${blocProfil()}</div>
    <div class="matching-mise">
      <section class="carte" aria-labelledby="t-criteres"><h2 id="t-criteres">Mes critères</h2><div id="zone-form">${zoneChargement("Chargement du formulaire…", "liste", 6)}</div></section>
      <section aria-labelledby="t-reco" class="pile"><h2 id="t-reco">Mes recommandations</h2>
        ${message({ type: "info", titre: "Comment lire les résultats ?", texte: "Le classement tient compte des critères satisfaits et des informations disponibles. Un critère inconnu reste hors du calcul de compatibilité. Le score ne prédit pas une embauche." })}
        <div id="zone-resultats" aria-live="polite">${resultatMemoire ? "" : message({ type: "vide", titre: "Pas encore de résultat", texte: "Renseignez au moins un critère, puis lancez le calcul." })}</div></section>
    </div>`));
  await formulaire(ctx);
  if (resultatMemoire && ctx.actuelle()) afficherResultats(resultatMemoire);
  completerProfil(ctx);
  if (ctx.query.get("lancer") === "1" && ctx.actuelle()) lancerDepuisProfil(ctx);
  return "Mon matching";
}

async function formulaire(ctx) {
  const zone = document.getElementById("zone-form");
  let ref;
  try { ref = await api.referentiels(); } catch (e) {
    if (!ctx.actuelle()) return;
    monter(zone, messageErreurApi(e, { reessayer: "recharger" }));
    zone.addEventListener("click", (ev) => { if (ev.target.closest("[data-action='recharger']")) formulaire(ctx); }, { once: true });
    return;
  }
  if (!ctx.actuelle()) return;
  const p = profilMemoire || {};
  const id = (n) => `m-${n}`;
  const sel = (v, choisi) => (v === choisi ? html`selected` : "");
  const coche = (b) => (b ? html`checked` : "");
  const idErr = idUnique("err");
  monter(zone, html`<form id="form-matching" class="pile" novalidate aria-describedby="${idErr}">
    <details class="demo-profils-details"><summary class="petit"><strong>Autres profils fictifs du banc d'essai</strong> (10 profils, 4 CV)</summary>
    <fieldset class="pile-s demo-profils"><legend>Tester avec un profil fictif</legend>
      <p class="aide">Profils et CV fictifs du banc de comparaison et de l'évaluation : aucune personne réelle. Ils utilisent le moteur enrichi V7.3.1.</p>
      <div class="champ"><label for="m-demo-profil">Profil saisi · 10 secteurs</label>
        <div class="ligne ligne-demo"><select id="m-demo-profil" aria-describedby="m-demo-profil-aide"><option value="">Choisir un profil…</option></select>
          <button type="button" class="bouton bouton-secondaire" id="m-demo-charger">Charger</button></div>
        <span class="aide" id="m-demo-profil-aide">Préremplit le formulaire ; tout reste modifiable avant le calcul.</span></div>
      <div class="champ"><label for="m-demo-cv">CV fictif · 4 CV évalués</label>
        <div class="ligne ligne-demo"><select id="m-demo-cv" aria-describedby="m-demo-cv-aide"><option value="">Choisir un CV…</option></select>
          <button type="button" class="bouton bouton-secondaire" id="m-demo-analyser">Analyser</button></div>
        <span class="aide" id="m-demo-cv-aide">Lecture réelle du fichier par l'extraction V7 : propositions à vérifier, comme pour votre CV.</span></div>
      <p class="petit" id="m-demo-etat" role="status" aria-live="polite"></p></fieldset></details>
    <fieldset class="pile-s cv-import"><legend>Partir de mon CV <span class="petit texte-2">(facultatif)</span></legend>
      <p class="aide" id="${id("cv")}-aide">PDF texte, DOCX ou TXT, 2 Mo au plus. Le fichier est lu en mémoire par le serveur WORKREPÈRE de cet ordinateur : ni envoyé ailleurs, ni conservé. Vous vérifiez chaque proposition avant le calcul.</p>
      <div class="ligne"><input type="file" id="${id("cv")}" name="cv" accept=".pdf,.docx,.txt" aria-describedby="${id("cv")}-aide">
        <button type="button" class="bouton bouton-secondaire" id="m-cv">Lire mon CV</button></div>
      <div id="zone-cv" aria-live="polite"></div></fieldset>
    <fieldset class="pile-s"><legend>Moteur de recommandation</legend>
      <label class="champ-case"><input type="radio" name="moteur" value="v7" ${coche(moteurMemoire === "v7")}><span><strong>Enrichi V7.3.1</strong> (par défaut) · référentiel complet, ROME et annonces</span></label>
      <label class="champ-case"><input type="radio" name="moteur" value="v6" ${coche(moteurMemoire === "v6")}><span><strong>Standard V6</strong> (historique) · 22 compétences, mêmes poids</span></label>
    </fieldset>
    <div class="champ"><label for="${id("metier")}">Métier ou intitulé recherché</label>
      <input id="${id("metier")}" name="metier" value="${p.metier || ""}" maxlength="100" autocomplete="off" placeholder="ex. assistant ressources humaines" aria-describedby="${id("metier")}-aide">
      <span class="aide" id="${id("metier")}-aide">Comparé aux mots de l'intitulé et du métier de l'annonce.</span></div>
    <fieldset class="pile-s comp-v7" id="m-comp-v7" ${moteurMemoire === "v7" ? "" : html`hidden`}><legend>Mes compétences <span class="petit texte-2">(référentiel enrichi)</span></legend>
      <p class="petit" id="m-v7-etat" role="status" aria-live="polite"></p>
      <div class="champ"><label for="m-v7-secteurs">Secteur professionnel</label>
        <select id="m-v7-secteurs" aria-describedby="m-v7-secteurs-aide"><option value="">Chargement des secteurs…</option></select>
        <span class="aide" id="m-v7-secteurs-aide">Les suggestions changent avec le secteur. Une compétence compte dans le matching quel que soit son secteur.</span></div>
      <div class="champ"><label for="${id("q7")}">Rechercher une compétence</label>
        <input id="${id("q7")}" name="q7" autocomplete="off" maxlength="60" placeholder="ex. comptabilité, Python, perfusion" role="combobox" aria-autocomplete="list" aria-controls="m-q7-res" aria-expanded="false" aria-describedby="${id("q7")}-aide">
        <span class="aide" id="${id("q7")}-aide">Dans tout le référentiel du moteur (savoirs et savoir-faire ROME, compétences des annonces).</span></div>
      <div id="m-q7-res" aria-live="polite"></div>
      <div class="pile-s"><p class="petit"><strong>Suggestions du secteur</strong></p>
        <div id="m-v7-secteur"></div></div>
      <div class="pile-s"><p class="petit"><strong>Savoir-être</strong> <span class="texte-2">· comptent pour moitié dans le critère compétences</span></p>
        <div id="m-v7-se"></div></div>
      <div class="pile-s selection-bloc"><div class="ligne-entre"><p class="petit" id="m-v7-compteur" aria-live="polite"><strong>Ma sélection · 0 compétence</strong></p>
        <button type="button" class="bouton bouton-discret petit" id="m-v7-vider">Réinitialiser</button></div>
        <div id="m-v7-choisies"></div></div>
      <details class="petit texte-2"><summary>Comment les secteurs sont-ils construits ?</summary><p id="m-v7-methode"></p></details></fieldset>
    <fieldset class="pile-s" id="m-comp-v6" ${moteurMemoire === "v7" ? html`hidden` : ""}><legend>Mes compétences <span class="petit texte-2">(moteur standard V6)</span></legend>
      <p class="aide">Les 22 compétences historiques que le moteur standard sait détecter dans les annonces. Le référentiel complet, par secteur, est celui du moteur enrichi V7.3.1.</p>
      <details class="criteres-mobile" open><summary>Afficher les ${ref.competences.length} compétences</summary>
        <div class="grille-cases">${ref.competences.map((c, i) => html`<label class="champ-case"><input type="checkbox" name="competences" value="${c}" id="${id("c" + i)}" ${coche((p.competences || []).includes(c))}>${c}</label>`)}</div>
      </details></fieldset>
    <div class="champ"><label for="${id("region")}">Région</label>
      <select id="${id("region")}" name="region"><option value="">Indifférent</option>${ref.regions.map((r) => html`<option value="${r}" ${sel(r, p.region)}>${r}</option>`)}</select></div>
    <div class="champ"><label for="${id("departement")}">Département ou collectivité (code)</label>
      <input id="${id("departement")}" name="departement" value="${p.departement || ""}" maxlength="3" placeholder="ex. 94" aria-describedby="${id("departement")}-err"><span class="erreur" id="${id("departement")}-err"></span></div>
    <div class="champ"><label for="${id("contrat")}">Type de contrat</label>
      <select id="${id("contrat")}" name="contrat"><option value="">Indifférent</option>${ref.contrats.map((c) => html`<option value="${c}" ${sel(c, p.contrat)}>${c}</option>`)}</select></div>
    <fieldset class="pile-s"><legend>Options</legend>
      <label class="champ-case"><input type="checkbox" name="contrat_obligatoire" ${coche(p.contrat_obligatoire)}>Contrat obligatoire (exclure les autres)</label>
      <label class="champ-case"><input type="checkbox" name="region_obligatoire" ${coche(p.region_obligatoire)}>Région obligatoire (exclure les autres)</label>
      <label class="champ-case"><input type="checkbox" name="actives_seulement" ${coche(p.actives_seulement)}>Annonces actives seulement (exclure aussi le statut inconnu)</label>
    </fieldset>
    <p class="petit texte-2">Expérience et rémunération : absentes des sources, non utilisées par le moteur. Les annonces hors période sont toujours exclues.</p>
    <p class="erreur" id="${idErr}" role="alert"></p>
    <div class="ligne"><button type="submit" class="bouton bouton-primaire">Calculer mon matching</button>
      <button type="reset" class="bouton bouton-discret" id="m-reset">Effacer</button></div>
  </form>`);
  const form = document.getElementById("form-matching");
  function invalider() {
    profilMemoire = null;
    resultatMemoire = null;
    document.getElementById(idErr).textContent = "";
    document.getElementById("m-departement-err").textContent = "";
    form.elements.departement.removeAttribute("aria-invalid");
    monter(document.getElementById("zone-resultats"),
      message({ type: "vide", titre: "Critères modifiés", texte: "Relancez la recherche pour obtenir vos recommandations." }));
  }
  invaliderCourant = invalider;
  form.addEventListener("input", (e) => { if (e.target.name !== "q7" && !e.target.id.startsWith("m-demo") && e.target.id !== "m-v7-secteurs") invalider(); });
  for (const r of form.querySelectorAll("input[name='moteur']")) r.addEventListener("change", () => {
    appliquerMoteur(r.value, invalider);
    monter(document.getElementById("zone-cv"), "");
  });
  if (moteurMemoire === "v7") { surveillerV7(); chargerCatalogueV7(invalider); }
  remplirDemo(ctx);
  document.getElementById("m-demo-charger").addEventListener("click", () => chargerProfilDemo(form, invalider));
  document.getElementById("m-demo-analyser").addEventListener("click", () => analyserCvDemo(ctx, form, invalider));
  document.getElementById("m-v7-vider").addEventListener("click", () => {
    competencesV7.clear();
    afficherChoisiesV7(invalider);
    invalider();
  });
  let attente;
  form.elements.q7.addEventListener("input", () => {
    clearTimeout(attente);
    attente = setTimeout(() => chercherV7(form.elements.q7.value.trim(), invalider), 250);
  });
  afficherChoisiesV7(invalider);
  form.addEventListener("reset", (e) => {
    e.preventDefault(); // Les valeurs par défaut peuvent provenir d'une recherche antérieure.
    for (const champ of form.querySelectorAll("input, select")) {
      if (champ.type === "checkbox") champ.checked = false;
      else if (champ.type !== "radio") champ.value = "";
    }
    competencesV7.clear();
    clearTimeout(attente);
    generation += 1;              // réponses CV ou recherche encore en cours : ignorées à leur arrivée
    monter(document.getElementById("zone-cv"), "");
    monter(document.getElementById("m-q7-res"), "");
    afficherChoisiesV7(invalider);
    invalider();
    monter(document.getElementById("zone-resultats"),
      message({ type: "vide", titre: "Pas encore de résultat", texte: "Renseignez au moins un critère." }));
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); calculer(ctx, form, idErr); });
  document.getElementById("m-cv").addEventListener("click", () => (moteurMemoire === "v7" ? lireCvV7(ctx, form, invalider) : lireCv(ctx, form)));
}

// Compétences du profil pas encore extraites (premier usage du profil) : extraction V7 réelle du CV fictif, puis reprise.
async function completerProfil(ctx) {
  const pa = profilDemoActif();
  const bouton = document.getElementById("m-enregistrer-profil");
  if (bouton) bouton.addEventListener("click", () => {
    definirCompetences([...competencesV7], "modifiee");
    const form = document.getElementById("form-matching");
    chargeDepuis = `${profilDemoActif().code}:${profilDemoActif().rev}`;
    if (form) profilMemoire = { ...profilMemoire, metier: form.elements.metier.value.trim() };
    monter(document.getElementById("zone-profil"), blocProfil());
    completerProfil(ctx);
    annoncer("Sélection enregistrée dans le profil de démonstration.");
  });
  if (pa.competences_source) return;
  try { await assurerCompetences(pa.code); } catch (e) {
    const z = document.getElementById("m-profil-etat");
    if (z && ctx.actuelle()) z.textContent = `CV non analysé : ${e.message} Les compétences restent à saisir.`;
    return;
  }
  if (!ctx.actuelle() || !document.getElementById("form-matching")) return;
  if (competencesV7.size === 0 && chargeDepuis === `${pa.code}:${pa.rev}`) {
    chargeDepuis = null;
    reprendreProfil();
    afficherChoisiesV7(invaliderCourant);
  }
  monter(document.getElementById("zone-profil"), blocProfil());
  completerProfil(ctx);
}

// « Lancer mes recommandations » (tableau de bord, profil) : calcul direct avec le profil repris.
async function lancerDepuisProfil(ctx) {
  const pa = profilDemoActif();
  if (!pa.competences_source) { try { await assurerCompetences(pa.code); } catch { /* le message reste affiché */ } }
  if (!ctx.actuelle()) return;
  if (competencesV7.size === 0) { chargeDepuis = null; reprendreProfil(); afficherChoisiesV7(invaliderCourant); }
  const form = document.getElementById("form-matching");
  if (form) form.requestSubmit();
}

function appliquerMoteur(valeur, invalider) {
  moteurMemoire = valeur;
  const radio = document.querySelector(`input[name='moteur'][value='${valeur}']`);
  if (radio) radio.checked = true;
  document.getElementById("m-comp-v7").hidden = moteurMemoire !== "v7";
  document.getElementById("m-comp-v6").hidden = moteurMemoire === "v7";
  if (moteurMemoire === "v7") { surveillerV7(); chargerCatalogueV7(invalider); }
}

// ── Catalogue V7 : secteurs (regroupements ergonomiques du banc de comparaison) et savoir-être ──
async function chargerCatalogueV7(invalider) {
  const zone = document.getElementById("m-v7-secteur");
  if (!zone) return;
  if (!catalogueV7) {
    monter(zone, html`<p class="petit texte-2">Chargement des compétences par secteur…</p>`);
    try { catalogueV7 = await api.catalogueV7(); } catch (e) {
      if (!e.annulee && document.getElementById("m-v7-secteur")) monter(zone, html`<p class="erreur" role="alert">Catalogue indisponible : ${e.message} La recherche reste possible.</p>`);
      return;
    }
  }
  if (!document.getElementById("m-v7-secteur")) return;
  const aide = document.getElementById("m-q7-aide");
  if (aide) aide.textContent = `Dans tout le référentiel du moteur : ${nombre(catalogueV7.competences_recherchables)} compétences détectables (savoirs et savoir-faire ROME, compétences des annonces).`;
  document.getElementById("m-v7-methode").textContent = `Secteurs : regroupements ergonomiques, pas une nomenclature ; une compétence compte dans le matching quel que soit son secteur. ${catalogueV7.methode}`;
  const secteurs = document.getElementById("m-v7-secteurs");
  monter(secteurs, html`${catalogueV7.secteurs.map((s) => html`<option value="${s.code}" ${s.code === secteurMemoire ? html`selected` : ""}>${s.libelle}${s.peu_represente ? " (peu représenté)" : ""}</option>`)}`);
  secteurs.onchange = () => {
    secteurMemoire = secteurs.value;
    afficherSecteurV7(invalider);
    annoncer("Suggestions mises à jour pour le secteur choisi.");
  };
  afficherSecteurV7(invalider);
}

const bascule = (c, titre) => html`<button type="button" class="chip chip-competence" data-basculer="${c.skill_id}" data-lib="${c.libelle}" aria-pressed="${String(competencesV7.has(c.skill_id))}" title="${titre}">${competencesV7.has(c.skill_id) ? "✓ " : ""}${c.libelle}</button>`;

function afficherSecteurV7(invalider) {
  const zone = document.getElementById("m-v7-secteur");
  const zoneSe = document.getElementById("m-v7-se");
  if (!zone || !catalogueV7) return;
  const s = catalogueV7.secteurs.find((x) => x.code === secteurMemoire) || catalogueV7.secteurs[0];
  monter(zone, html`<p class="petit texte-2">${s.competences.length} compétences proposées · ${nombre(s.annonces)} annonce${s.annonces > 1 ? "s" : ""} du secteur avec compétences observées.</p>
    ${s.peu_represente ? html`<p class="petit attention-secteur"><strong>Secteur peu représenté dans le corpus</strong> : propositions tirées surtout des fiches ROME du secteur, sans classement par l'usage. Complétez avec la recherche.</p>` : ""}
    <div class="puces">${s.competences.map((c) => bascule(c, c.annonces ? `Citée par ${nombre(c.annonces)} annonce(s) rattachée(s) au secteur` : "Compétence d'une fiche ROME du secteur"))}</div>`);
  monter(zoneSe, html`<div class="puces">${catalogueV7.savoir_etre.map((c) => bascule(c, "Savoir-être reconnu par le moteur (4 notions)"))}</div>`);
  const basculer = (ev) => {
    const b = ev.target.closest("[data-basculer]");
    if (!b) return;
    if (competencesV7.has(b.dataset.basculer)) competencesV7.delete(b.dataset.basculer);
    else competencesV7.set(b.dataset.basculer, b.dataset.lib);
    afficherChoisiesV7(invalider);
    invalider();
  };
  zone.onclick = basculer;
  zoneSe.onclick = basculer;
}

// ── Profils et CV fictifs (démonstration) ──
const SECTEUR_PROFIL = { Data: "data", RH: "rh", Administration: "administration", Finance: "finance", "Santé": "sante",
  Restauration: "restauration", Commerce: "commerce", Enseignement: "enseignement", Transport: "transport", Technique: "technique" };
async function remplirDemo(ctx) {
  const etat = document.getElementById("m-demo-etat");
  let profils, cvs;
  try { [profils, cvs] = await Promise.all([api.profilsDemoV7(), api.cvDemo()]); } catch (e) {
    if (!e.annulee && ctx.actuelle() && etat) etat.textContent = `Profils fictifs indisponibles : ${e.message}`;
    return;
  }
  if (!ctx.actuelle() || !document.getElementById("m-demo-profil")) return;
  profilsDemo = profils;
  monter(document.getElementById("m-demo-profil"), html`<option value="">Choisir un profil…</option>${profils.map((p, i) => html`<option value="${i}">${p.secteur} · ${p.metier}</option>`)}`);
  monter(document.getElementById("m-demo-cv"), html`<option value="">Choisir un CV…</option>${cvs.map((c) => html`<option value="${c.code}" data-format="${c.format}">${c.libelle} (${c.format.toUpperCase()})</option>`)}`);
}

function chargerProfilDemo(form, invalider) {
  const etat = document.getElementById("m-demo-etat");
  const p = profilsDemo[Number(document.getElementById("m-demo-profil").value)];
  if (document.getElementById("m-demo-profil").value === "" || !p) { etat.textContent = "Choisissez d'abord un profil."; return; }
  const f = form.elements;
  generation += 1;
  monter(document.getElementById("zone-cv"), "");
  monter(document.getElementById("m-q7-res"), "");
  f.metier.value = p.metier;
  f.region.value = p.region || "";
  f.departement.value = "";
  f.contrat.value = p.contrat || "";
  f.contrat_obligatoire.checked = p.contrat_obligatoire;
  f.region_obligatoire.checked = p.region_obligatoire;
  f.actives_seulement.checked = false;
  competencesV7.clear();
  for (const c of p.competences) competencesV7.set(c.skill_id, c.libelle);
  secteurMemoire = SECTEUR_PROFIL[p.nom] || secteurMemoire;
  appliquerMoteur("v7", invalider);
  afficherChoisiesV7(invalider);
  chargerCatalogueV7(invalider);
  invalider();
  etat.textContent = `Profil fictif « ${p.secteur} » chargé : ${p.competences.length} compétence(s)${p.contrat_obligatoire ? `, contrat ${p.contrat} obligatoire` : ""}${p.region_obligatoire ? `, région ${p.region} obligatoire` : ""}. Modifiez si besoin, puis lancez le calcul.`;
}

async function analyserCvDemo(ctx, form, invalider) {
  const etat = document.getElementById("m-demo-etat");
  const choix = document.getElementById("m-demo-cv");
  const option = choix.selectedOptions[0];
  if (!choix.value) { etat.textContent = "Choisissez d'abord un CV fictif."; return; }
  appliquerMoteur("v7", invalider);
  const zone = document.getElementById("zone-cv");
  monter(zone, zoneChargement("Lecture du CV fictif…", "liste", 2));
  const g = generation;
  let contenu;
  try { contenu = await api.fichierCvDemo(choix.value); } catch (e) {
    if (!e.annulee && ctx.actuelle() && g === generation) monter(zone, message({ type: "erreur", titre: "CV fictif indisponible", texte: e.message }));
    return;
  }
  if (g !== generation || !ctx.actuelle()) return;
  etat.textContent = `${option.textContent} : analyse par l'extraction V7 (même parcours qu'un CV importé).`;
  analyserContenuCvV7(ctx, form, invalider, contenu, option.dataset.format);
}

// Disponibilité du moteur V7 : l'index est chargé une fois (préchargé par le lanceur). Tant qu'il n'est pas prêt,
// l'utilisateur le voit ; s'il est indisponible, rien ne bascule en silence vers la V6 : le message le propose.
async function surveillerV7() {
  const zone = document.getElementById("m-v7-etat");
  if (!zone) return;
  let e;
  try { e = await api.etatV7(); } catch (err) {
    if (!err.annulee) zone.textContent = "État du moteur enrichi inconnu (API injoignable).";
    return;
  }
  if (e.etat === "pret") { zone.textContent = `Moteur enrichi prêt (${e.versions.referentiel}).`; return; }
  if (e.etat === "indisponible") {
    monter(zone, html`<span class="erreur">Moteur enrichi V7.3.1 indisponible sur ce poste (index absent ou obsolète).</span>
      <button type="button" class="bouton bouton-secondaire petit" id="m-v7-vers-v6">Utiliser le moteur standard V6</button>`);
    document.getElementById("m-v7-vers-v6").addEventListener("click", () => document.querySelector("input[name='moteur'][value='v6']")?.click());
    return;
  }
  zone.textContent = e.etat === "chargement"
    ? `Préparation du moteur enrichi en cours (${Math.round(e.depuis_s)} s ; 5 à 25 s au premier lancement)…`
    : "Moteur enrichi non encore chargé : la première recherche le prépare (5 à 25 s).";
  if (e.etat === "chargement" && document.getElementById("m-v7-etat")) setTimeout(surveillerV7, 2000);
}

// Incrémenté par « Effacer » : une réponse arrivée après la réinitialisation n'est pas affichée.
let generation = 0;

async function chercherV7(q, invalider) {
  const zone = document.getElementById("m-q7-res");
  if (q.length < 2) { monter(zone, ""); return; }
  const g = generation;
  let r;
  try { r = await api.competencesV7(q); } catch (e) {
    if (!e.annulee && g === generation) monter(zone, html`<p class="erreur" role="alert">${e.message}</p>`);
    return;
  }
  if (g !== generation) return;
  const champ = document.getElementById("m-q7");
  if (champ) champ.setAttribute("aria-expanded", String(r.length > 0));
  monter(zone, r.length ? html`<ul class="liste-propositions" role="listbox" aria-label="Compétences proposées">${r.map((c) => html`<li role="option" aria-selected="${String(competencesV7.has(c.skill_id))}"><button type="button" class="bouton bouton-discret petit" data-id="${c.skill_id}" data-lib="${c.libelle}" ${competencesV7.has(c.skill_id) ? html`disabled` : ""}>${competencesV7.has(c.skill_id) ? "✓" : "+"} ${c.libelle}</button> <span class="petit texte-2">${c.categorie || ""}</span></li>`)}</ul>`
    : html`<p class="petit texte-2">Aucune compétence du référentiel ne correspond.</p>`);
  zone.onclick = (ev) => {
    const b = ev.target.closest("button[data-id]");
    if (!b) return;
    competencesV7.set(b.dataset.id, b.dataset.lib);
    b.disabled = true;
    b.textContent = `✓ ${b.dataset.lib}`;
    afficherChoisiesV7(invalider);
    invalider();
  };
}

function afficherChoisiesV7(invalider) {
  const zone = document.getElementById("m-v7-choisies");
  if (!zone) return;
  const n = competencesV7.size;
  const compteur = document.getElementById("m-v7-compteur");
  if (compteur) monter(compteur, html`<strong>Ma sélection · ${n} compétence${n > 1 ? "s" : ""}</strong>`);
  const vider = document.getElementById("m-v7-vider");
  if (vider) vider.disabled = !n;
  monter(zone, n ? html`<div class="puces selection-v7">${[...competencesV7].map(([sid, lib]) => html`<button type="button" class="puce puce-acquise puce-retirable" data-retirer="${sid}" aria-label="Retirer ${lib}">${lib}<span aria-hidden="true">×</span></button>`)}</div>`
    : html`<p class="petit texte-2">Aucune compétence sélectionnée : cherchez-en une, parcourez un secteur ou chargez un profil fictif.</p>`);
  afficherSecteurV7(invalider);
  zone.onclick = (ev) => {
    const b = ev.target.closest("[data-retirer]");
    if (!b) return;
    competencesV7.delete(b.dataset.retirer);
    afficherChoisiesV7(invalider);
    invalider();
  };
}

// CV avec le référentiel V7 : chaque compétence est une proposition à cocher ou décocher avant report.
async function lireCvV7(ctx, form, invalider) {
  const zone = document.getElementById("zone-cv");
  const fichier = form.elements.cv.files[0];
  if (!fichier) { monter(zone, html`<p class="erreur" role="alert">Choisissez d'abord un fichier.</p>`); return; }
  const format = (fichier.name.split(".").pop() || "").toLowerCase();
  if (!["pdf", "docx", "txt"].includes(format)) {
    monter(zone, html`<p class="erreur" role="alert">Format non pris en charge : PDF, DOCX ou TXT. La saisie manuelle reste possible.</p>`);
    return;
  }
  analyserContenuCvV7(ctx, form, invalider, await fichier.arrayBuffer(), format);
}

async function analyserContenuCvV7(ctx, form, invalider, contenu, format) {
  const zone = document.getElementById("zone-cv");
  monter(zone, zoneChargement("Lecture du CV…", "liste", 2));
  const g = generation;
  let r;
  try { r = await api.analyserCvV7(contenu, format); } catch (e) {
    if (e.annulee || !ctx.actuelle() || g !== generation) return;
    monter(zone, message({ type: "erreur", titre: "CV non lu", texte: `${e.message} Vous pouvez remplir le formulaire vous-même.` }));
    return;
  }
  if (g !== generation) return;
  if (!ctx.actuelle()) return;
  const metier = r.metiers_proposes[0];
  monter(zone, html`<div class="carte pile-s propositions-cv">
    <p><strong>Propositions à vérifier</strong> · référentiel ${r.referentiel}</p>
    <p>Métier : ${metier ? html`<strong>${metier.libelle}</strong> <span class="petit texte-2">(fiche ROME ${metier.code_rome} · ${metier.appellation_rome})</span>` : html`<span class="texte-2">aucun intitulé reconnu dans le référentiel ROME, à saisir vous-même</span>`}</p>
    <p>Compétences citées dans le CV (${r.competences.length}) : décochez celles que vous ne souhaitez pas retenir.</p>
    <div class="grille-cases">${r.competences.map((c, i) => html`<label class="champ-case" title="Terme reconnu : ${c.preuve}"><input type="checkbox" name="cv7" value="${c.skill_id}" data-lib="${c.libelle}" checked>${c.libelle}${c.contexte !== "cité" ? html` <span class="petit texte-2">(${c.contexte})</span>` : ""}</label>`)}</div>
    <div class="ligne"><button type="button" class="bouton bouton-primaire" id="m-cv-appliquer">Reporter dans le formulaire</button>
      <button type="button" class="bouton bouton-discret" id="m-cv-ignorer">Ignorer</button></div>
    <p class="petit texte-2">${r.avertissement}</p></div>`);
  document.getElementById("m-cv-ignorer").addEventListener("click", () => { monter(zone, ""); form.elements.cv.value = ""; });
  document.getElementById("m-cv-appliquer").addEventListener("click", () => {
    if (metier) form.elements.metier.value = metier.libelle;
    for (const c of zone.querySelectorAll("input[name='cv7']:checked")) competencesV7.set(c.value, c.dataset.lib);
    form.elements.cv.value = "";
    afficherChoisiesV7(invalider);
    invalider();
    monter(zone, html`<p class="petit" role="status">Propositions reportées. Vérifiez, retirez ou ajoutez des compétences, puis lancez le calcul.</p>`);
    form.elements.metier.focus();
  });
}

// CV : l'API propose, l'utilisateur dispose. Rien n'est appliqué au formulaire sans son clic.
async function lireCv(ctx, form) {
  const zone = document.getElementById("zone-cv");
  const fichier = form.elements.cv.files[0];
  if (!fichier) { monter(zone, html`<p class="erreur" role="alert">Choisissez d'abord un fichier.</p>`); return; }
  const format = (fichier.name.split(".").pop() || "").toLowerCase();
  if (!["pdf", "docx", "txt"].includes(format)) {
    monter(zone, html`<p class="erreur" role="alert">Format non pris en charge : PDF, DOCX ou TXT. La saisie manuelle reste possible.</p>`);
    return;
  }
  monter(zone, zoneChargement("Lecture du CV…", "liste", 2));
  const g = generation;
  let r;
  try { r = await api.analyserCv(await fichier.arrayBuffer(), format); } catch (e) {
    if (e.annulee || !ctx.actuelle() || g !== generation) return;
    monter(zone, message({ type: "erreur", titre: "CV non lu", texte: `${e.message} Vous pouvez remplir le formulaire vous-même.` }));
    return;
  }
  if (g !== generation) return;
  if (!ctx.actuelle()) return;
  const metier = r.metiers_proposes[0];
  monter(zone, html`<div class="carte pile-s propositions-cv">
    <p><strong>Propositions à vérifier</strong></p>
    <p>Métier : ${metier ? html`<strong>${metier.libelle}</strong> <span class="petit texte-2">(appellation ROME ${metier.code_rome} · ${metier.appellation_rome})</span>` : html`<span class="texte-2">aucun intitulé reconnu dans le référentiel ROME, à saisir vous-même</span>`}</p>
    <p>Compétences utilisables par le moteur (${r.competences_matching.length}) :</p>
    ${r.competences_matching.length ? puces(r.competences_matching, "referentiel") : html`<p class="petit texte-2">Aucune.</p>`}
    ${r.autres_notions.length ? html`<p class="petit texte-2">Également repérées, mais absentes des compétences détectées dans les annonces : elles ne changent pas le score (${r.autres_notions.length}).</p>${puces(r.autres_notions, "referentiel")}` : ""}
    ${r.lignes_formations || r.lignes_experiences ? html`<p class="petit texte-2">Rubriques lues : ${r.lignes_formations} ligne(s) de formation, ${r.lignes_experiences} ligne(s) d'expérience. Leur texte n'est ni renvoyé ni affiché ; formation et expérience ne sont pas des critères du moteur (absentes des sources).</p>` : ""}
    <div class="ligne"><button type="button" class="bouton bouton-primaire" id="m-cv-appliquer">Reporter dans le formulaire</button>
      <button type="button" class="bouton bouton-discret" id="m-cv-ignorer">Ignorer</button></div>
    <p class="petit texte-2">${r.avertissement}</p></div>`);
  document.getElementById("m-cv-ignorer").addEventListener("click", () => { monter(zone, ""); form.elements.cv.value = ""; });
  document.getElementById("m-cv-appliquer").addEventListener("click", () => {
    if (metier) form.elements.metier.value = metier.libelle;
    for (const c of form.querySelectorAll("input[name='competences']")) {
      if (r.competences_matching.includes(c.value)) c.checked = true;
    }
    form.elements.cv.value = "";
    form.dispatchEvent(new Event("input"));
    monter(zone, html`<p class="petit" role="status">Propositions reportées. Vérifiez, corrigez ou décochez, puis lancez le calcul.</p>`);
    form.elements.metier.focus();
  });
}

async function calculer(ctx, form, idErr) {
  const f = form.elements;
  const profil = {
    metier: f.metier.value.trim() || null,
    competences: moteurMemoire === "v7" ? [...competencesV7.keys()]
      : [...form.querySelectorAll("input[name='competences']:checked")].map((c) => c.value),
    region: f.region.value || null,
    departement: f.departement.value.trim().toUpperCase() || null,
    contrat: f.contrat.value || null,
    contrat_obligatoire: f.contrat_obligatoire.checked,
    region_obligatoire: f.region_obligatoire.checked,
    actives_seulement: f.actives_seulement.checked,
  };
  const erreur = document.getElementById(idErr);
  const champDep = f.departement;
  const depInvalide = profil.departement && !/^(0[1-9]|[1-8]\d|9[0-5]|2A|2B|97[1-8]|98[678])$/.test(profil.departement);
  champDep.setAttribute("aria-invalid", depInvalide ? "true" : "false");
  document.getElementById(`${champDep.id}-err`).textContent = depInvalide ? "Code de département inconnu (ex. 01, 75, 2A, 974)." : "";
  let texte = "";
  if (depInvalide) texte = "Le code de département n'est pas valide.";
  else if (!profil.metier && !profil.competences.length && !profil.region && !profil.departement && !profil.contrat) texte = "Renseignez au moins un critère : métier, compétence, lieu ou contrat.";
  else if (profil.contrat_obligatoire && !profil.contrat) texte = "Choisissez un type de contrat pour le rendre obligatoire.";
  else if (profil.region_obligatoire && !profil.region) texte = "Choisissez une région pour la rendre obligatoire.";
  erreur.textContent = texte;
  if (texte) { (depInvalide ? champDep : form.querySelector("input, select")).focus(); return; }
  resultatMemoire = null;
  profilMemoire = profil;
  const zone = document.getElementById("zone-resultats");
  monter(zone, zoneChargement("Calcul du matching en cours…", "cartes", 3));
  let r;
  const v7 = moteurMemoire === "v7";
  try { r = await (v7 ? api.matchingV7(profil) : api.matching(profil)); } catch (e) {
    if (e.annulee || !ctx.actuelle() || profilMemoire !== profil) return;
    monter(zone, v7 && e.statut === 503
      ? message({ type: "erreur", titre: "Moteur enrichi indisponible", texte: `${e.message} Le moteur standard V6 reste utilisable : sélectionnez-le, puis relancez le calcul.` })
      : messageErreurApi(e));
    return;
  }
  if (!ctx.actuelle() || profilMemoire !== profil) return;
  resultatMemoire = { ...r, v7 };
  enregistrerRecommandations(r, v7 ? "Enrichi V7.3.1" : "Standard V6");
  afficherResultats(resultatMemoire);
  annoncer(`${r.recommandations.length} recommandation(s) calculée(s).`);
}

function afficherResultats(r) {
  const zone = document.getElementById("zone-resultats");
  const n = r.recommandations.length;
  const entete = html`<p class="petit texte-2">${nombre(r.offres_examinees)} annonces examinées après présélection${r.preselection_tronquee ? " (présélection plafonnée : précisez vos critères pour examiner d'autres annonces)" : ""}.</p>`;
  if (!n) {
    monter(zone, html`${entete}${message({ type: "vide", titre: "Aucune correspondance suffisante", texte: "Précisez le métier ou ajoutez une compétence spécifique. Une seule compétence générale ne suffit pas. Vérifiez aussi vos conditions obligatoires.", actions: html`<a class="bouton bouton-secondaire" href="#/metiers">Voir les métiers</a>` })}`);
    return;
  }
  monter(zone, html`${entete}
    ${r.v7 ? html`<p class="petit"><strong>Moteur enrichi V7.3.1</strong> · ${r.versions.referentiel} · fiches ROME du métier : ${r.codes_rome_metier.join(", ") || "aucune reconnue"}</p>` : html`<p class="petit"><strong>Moteur standard V6</strong> (historique) · 22 compétences</p>`}
    <ol class="pile" style="list-style:none;padding:0;margin:0">${r.recommandations.map(r.v7 ? carteRecommandationV7 : carteRecommandation)}</ol>
    ${n < 5 ? message({ type: "info", titre: `${n} offre${n > 1 ? "s" : ""} seulement`, texte: "WORKREPÈRE ne complète pas la liste avec des offres moins pertinentes.", actions: html`<a class="bouton bouton-discret" href="#/offres?statut=active">Rechercher autrement</a>` }) : ""}
    <p class="mention-source">${r.avertissement}</p>`);
}

function carteRecommandation(rec) {
  const demandes = Object.keys(rec.details);
  const evalues = demandes.filter((c) => rec.details[c] !== null);
  const o = rec.offre;
  const limite = evalues.length < 2 || (!rec.details.metier && !rec.details.competences);
  const ecarts = evalues.filter(c => rec.details[c] === 0).map(c => CRITERES[c] || c);
  const totalComp = rec.competences_communes.length + rec.competences_manquantes.length;
  const lieu = [o.ville, o.region].filter(Boolean).join(", ");
  return html`<li class="carte recommandation">
    <span class="rang" aria-hidden="true">${rec.rang}</span>
    <div class="pile-s">
      <div class="ligne">${badgeContrat(o.contrat)}${badgeSource(o.source)}${badgeStatut(o.statut)}</div>
      <h3><span class="visuellement-cache">Recommandation ${rec.rang} : </span>${o.titre || "Intitulé non renseigné"}</h3>
      <p class="texte-2 petit">${o.entreprise || "Employeur non renseigné"}${lieu ? ` · ${lieu}` : ""}</p>
      ${ecarts.length ? html`<p><strong>Préférences non satisfaites</strong> · ${ecarts.join(", ")}</p>` : ""}
      ${rec.details.competences !== undefined && rec.details.competences !== null && totalComp ? html`<p><strong>${rec.competences_communes.length} des ${totalComp} compétences citées dans l'annonce</strong> figurent dans votre profil.</p>` : ""}
      ${rec.competences_communes.length ? puces(rec.competences_communes, "acquise") : ""}
      ${rec.competences_manquantes.length ? html`<p class="petit texte-2">Citées par l'annonce, absentes de votre profil :</p>${puces(rec.competences_manquantes, "a_acquerir")}` : ""}
      <details class="pile-s"><summary class="petit"><strong>Détail du score</strong></summary>
        <div class="criteres-detail">${demandes.map((c) => html`<div class="critere">${CRITERES[c] || c}<strong>${rec.details[c] === null ? "non évaluable" : `${String(rec.details[c]).replace(".", ",")} / 100`}</strong></div>`)}</div>
        <p class="petit">${rec.explication}</p>
        <p class="petit texte-2">Compatibilité sur les critères connus · ${String(rec.compatibilite).replace(".", ",")}/100. Couverture · ${rec.couverture} %. Score de classement (${String(rec.score_ajuste).replace(".", ",")}/100) = compatibilité × (0,5 + 0,5 × couverture exprimée entre 0 et 1).</p>
      </details>
      ${rec.criteres_non_evaluables.length ? html`<p class="petit texte-2">Non évaluable faute d'information dans l'annonce : ${rec.criteres_non_evaluables.map((c) => CRITERES[c] || c).join(", ")}.</p>` : ""}
      <div class="ligne"><a class="bouton bouton-secondaire" href="#/offres/${encodeURIComponent(o.id_offre)}">Voir l'offre<span class="visuellement-cache"> ${o.titre || ""}</span></a>${boutonFavori(o)}</div>
    </div>
    <div class="score-bloc">
      ${limite ? html`<strong>Informations limitées</strong>` : html`
        <span class="petit texte-2">Score de classement</span>
        <span class="score">${String(rec.score_ajuste).replace(".", ",")}<span class="petit texte-2">/100</span></span>`}

      <span class="petit texte-2">Couverture · ${Math.round(rec.couverture)} %</span>
      <span class="jauge" role="img" aria-label="${evalues.length} critères évalués sur ${demandes.length} demandés">${demandes.map((c) => html`<span class="${rec.details[c] !== null ? "rempli" : ""}"></span>`)}</span>
      <span class="petit texte-2">${evalues.length} critère${evalues.length > 1 ? "s" : ""} évalué${evalues.length > 1 ? "s" : ""} sur ${demandes.length}</span>
    </div>
  </li>`;
}

const MODALITES = { exige: "exigée", souhaite: "souhaitée", facultatif: "facultative" };
const GROUPES_ABSENTES = [["exige", "présentée comme exigée", "présentées comme exigées"], ["souhaite", "souhaitée", "souhaitées"],
  ["facultatif", "facultative", "facultatives"], ["mentionne", "citée sans précision", "citées sans précision"]];
const VISIBLES_ABSENTES = 8;

// Compétences citées par l'annonce et absentes du profil (champ API competences_offre_non_declarees, sans effet sur
// le score). Total affiché = longueur du champ = formulations explicites + indices nominaux. Seule la modalité
// « exige » est présentée comme exigée ; les compétences de la seule fiche ROME n'appartiennent pas à ce champ.
const NIVEAUX = { "observée": "compétences citées par l'annonce", "référentielle": "compétences plausibles d'après la fiche ROME",
  "non vérifiable": "annonce sans information sur les compétences", "aucune": "aucune compétence commune", "sans objet": "pas de compétence demandée" };

function blocAbsentes(liste) {
  if (!liste.length) return "";
  const explicites = liste.filter((c) => !c.indice);
  const indices = liste.filter((c) => c.indice);
  const resume = GROUPES_ABSENTES.map(([m, un, plusieurs]) => [explicites.filter((c) => c.modalite === m).length, un, plusieurs])
    .filter(([n]) => n).map(([n, un, plusieurs]) => `${n} ${n > 1 ? plusieurs : un}`).join(", ");
  const libelle = (c) => c.libelle + (MODALITES[c.modalite] ? ` (${MODALITES[c.modalite]})` : "");
  const visibles = explicites.slice(0, VISIBLES_ABSENTES);
  const reste = explicites.slice(VISIBLES_ABSENTES);
  return html`<div class="pile-s absentes-v7">
    <p class="petit"><strong>Compétences citées par l'annonce, absentes de votre profil · ${liste.length}</strong>
      <span class="texte-2">(${explicites.length} formulation${explicites.length > 1 ? "s" : ""} explicite${explicites.length > 1 ? "s" : ""}${indices.length ? ` + ${indices.length} indice${indices.length > 1 ? "s" : ""} nominal${indices.length > 1 ? "aux" : ""}` : ""})</span></p>
    ${explicites.length ? html`<p class="petit texte-2">${resume}.</p>${puces(visibles.map(libelle), "a_acquerir")}
      ${reste.length ? html`<details><summary class="petit">${reste.length > 1 ? `Voir les ${reste.length} autres` : "Voir l'autre"}</summary>${puces(reste.map(libelle), "a_acquerir")}</details>` : ""}` : ""}
    ${indices.length ? html`<details><summary class="petit texte-2">${indices.length} indice${indices.length > 1 ? "s" : ""} nominal${indices.length > 1 ? "aux" : ""} : formulation proche, à interpréter avec prudence, pas une exigence</summary>${puces(indices.map((c) => c.libelle), "referentiel")}</details>` : ""}
  </div>`;
}

function carteRecommandationV7(rec) {
  const demandes = Object.keys(rec.details);
  const evalues = demandes.filter((c) => rec.details[c] !== null);
  const o = rec.offre;
  const lieu = [o.ville, o.region].filter(Boolean).join(", ");
  const libs = (l) => l.map((c) => c.libelle);
  const ecarts = evalues.filter(c => rec.details[c] === 0).map(c => CRITERES[c] || c);
  const modalites = rec.modalites || {};
  const mod = (c) => (modalites[c.skill_id] || {}).modalite;
  const indices = rec.competences_observees_communes.filter((c) => (modalites[c.skill_id] || {}).methode === "nominale");
  const explicites = rec.competences_observees_communes.filter((c) => !indices.includes(c));
  return html`<li class="carte recommandation">
    <span class="rang" aria-hidden="true">${rec.rang}</span>
    <div class="pile-s">
      <div class="ligne">${badgeContrat(o.contrat)}${badgeSource(o.source)}${badgeStatut(o.statut)}</div>
      <h3><span class="visuellement-cache">Recommandation ${rec.rang} : </span>${o.titre || "Intitulé non renseigné"}</h3>
      <p class="texte-2 petit">${o.entreprise || "Employeur non renseigné"}${lieu ? ` · ${lieu}` : ""}</p>
      ${rec.metier_via ? html`<p class="petit">Métier : correspondance par ${rec.metier_via}.</p>` : ""}
      ${ecarts.length ? html`<p><strong>Préférences non satisfaites</strong> · ${ecarts.join(", ")}</p>` : ""}
      ${explicites.length ? html`<p class="petit"><strong>Citées dans l'annonce et dans votre profil</strong></p>${puces(explicites.map((c) => c.libelle + (MODALITES[mod(c)] ? ` (${MODALITES[mod(c)]})` : "")), "acquise")}` : ""}
      ${blocAbsentes(rec.competences_offre_non_declarees || [])}
      ${indices.length ? html`<p class="petit"><strong>Indices relevés dans l'annonce</strong> (formulation proche, crédit partiel)</p>${puces(libs(indices), "referentiel")}` : ""}
      ${rec.competences_referentielles_communes.length ? html`<p class="petit"><strong>Dans votre profil et dans la fiche ROME du métier</strong> · ${rec.competences_referentielles_communes.length} (référentiel, non citées par l'annonce)</p>${puces(libs(rec.competences_referentielles_communes), "referentiel")}` : ""}
      ${(rec.competences_non_mentionnees || []).length ? html`<p class="petit texte-2">Non mentionnées dans la description : ${libs(rec.competences_non_mentionnees).join(", ")} (non demandées, sans incompatibilité démontrée).</p>` : ""}
      ${rec.competences_non_verifiables.length ? html`<p class="petit texte-2">Non vérifiables (annonce sans description, absentes de la fiche ROME) : ${libs(rec.competences_non_verifiables).join(", ")}.</p>` : ""}
      <details class="pile-s"><summary class="petit"><strong>Détail du score</strong></summary>
        <div class="criteres-detail">${demandes.map((c) => html`<div class="critere">${CRITERES[c] || c}<strong>${rec.details[c] === null ? "non vérifiable" : `${String(rec.details[c]).replace(".", ",")} / 100`}</strong></div>`)}</div>
        ${rec.preuves.length ? html`<p class="petit">Extraits de l'annonce :</p><ul class="petit">${rec.preuves.map((p) => html`<li>« ${p} »</li>`)}</ul>` : ""}
        <p class="petit">${rec.explication}</p>
        <p class="petit texte-2">Compatibilité sur les critères connus · ${String(rec.compatibilite).replace(".", ",")}/100. Couverture · ${rec.couverture} %. Score de classement · ${String(rec.score_ajuste).replace(".", ",")}/100 (des compétences non vérifiables comptent pour une valeur neutre de 50/100).</p>
      </details>
      <div class="ligne"><a class="bouton bouton-secondaire" href="#/offres/${encodeURIComponent(o.id_offre)}">Voir l'offre<span class="visuellement-cache"> ${o.titre || ""}</span></a>${boutonFavori(o)}</div>
    </div>
    <div class="score-bloc">
      <span class="petit texte-2">Score de classement</span>
      <span class="score">${String(rec.score_ajuste).replace(".", ",")}<span class="petit texte-2">/100</span></span>
      <span class="petit texte-2">Preuve · ${NIVEAUX[rec.niveau_preuve] || rec.niveau_preuve}</span>
      <span class="petit texte-2">${evalues.length} critère${evalues.length > 1 ? "s" : ""} évalué${evalues.length > 1 ? "s" : ""} sur ${demandes.length}</span>
    </div>
  </li>`;
}
