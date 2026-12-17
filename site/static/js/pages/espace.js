// Espace candidat de démonstration : #/candidat/profil, /cv, /favoris, /candidatures, /aide.
// Données fictives seulement (4 CV fictifs), conservées sur cet appareil (demo.js) ; compétences issues de
// l'extraction V7 réelle du CV fictif ; aucune candidature n'est transmise ; aucun compte.
import { html, monter, annoncer, dateCourte, nombre } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { message, messageErreurApi, zoneChargement, badgeContrat, badgeStatut, badgeSource, icone, puces } from "../composants.js";
import { MENTION_DISPONIBILITE } from "../libelles.js";
import {
  PROFILS_FICTIFS, STATUTS_CANDIDATURE, profil, activer, modifierIdentite, definirCompetences, assurerCompetences,
  extraireCompetencesCv, reinitialiserProfil, reinitialiserTout, supprimerFavori, ajouterCandidature, candidature,
  modifierCandidature, supprimerCandidature, stockagePersistant, initiales, nomAffiche,
} from "../demo.js";

const PAGES = {
  profil: ["Mon profil", afficherProfil],
  cv: ["Mon CV", afficherCv],
  favoris: ["Mes favoris", afficherFavoris],
  candidatures: ["Mes candidatures", afficherCandidatures],
  aide: ["Paramètres et aide", afficherAide],
};

export async function afficher(ctx) {
  const [titre, rendre] = PAGES[ctx.params[0]];
  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: `#/candidat/${ctx.params[0]}`, fil: [["Candidat", "#/candidat"], [titre]] },
    html`<div id="espace" class="pile"></div>`));
  rendre(ctx);
  return titre;
}

const zone = () => document.getElementById("espace");
const bandeauDemo = (texte) => message({ type: "demo", titre: "Profil de démonstration", texte });
const lignes = (t) => String(t || "").split("\n").map((l) => l.trim()).filter(Boolean).slice(0, 12);
const choixProfil = (p) => html`<a class="bouton bouton-discret petit" href="#/candidat/profil">Changer de profil</a>`;

function enteteProfil(p) {
  return html`<section class="carte carte-profil" aria-label="Profil actif">
    <span class="avatar avatar-grand" aria-hidden="true">${initiales(p)}</span>
    <div class="pile-s"><strong class="profil-nom">${nomAffiche(p)}</strong><span class="texte-2">${[p.titre, p.ville || p.region].filter(Boolean).join(" · ")}</span>
      <span class="badge badge-sans-point badge-demo">Profil de démonstration</span></div>
    ${choixProfil(p)}</section>`;
}

// ── Mon profil ──
function afficherProfil(ctx) {
  const p = profil();
  const opt = (v, liste) => liste.map((x) => html`<option value="${x}" ${x === v ? html`selected` : ""}>${x}</option>`);
  monter(zone(), html`
    <header><span class="surtitre">Mon profil</span><h1>Votre profil <span class="accent">candidat</span></h1>
      <p class="intro">Choisissez l'un des quatre CV fictifs, puis ajustez le profil. Il alimente votre matching, vos favoris et vos candidatures.</p></header>
    ${bandeauDemo("Personnes fictives : identité, formation et expériences recopiées des CV fictifs du projet ; compétences extraites de ces CV par le moteur V7. Vos modifications restent sur cet appareil (stockage local du navigateur), sans compte ni envoi.")}
    <section class="pile-s" aria-labelledby="t-choix"><h2 id="t-choix">Choisir un profil</h2>
      <div class="choix-profils">${Object.entries(PROFILS_FICTIFS).map(([code]) => {
        const x = profil(code);
        const actif = code === p.code;
        return html`<button type="button" class="carte choix-profil" data-profil="${code}" aria-pressed="${String(actif)}">
          <span class="avatar" aria-hidden="true">${initiales(x)}</span><span class="pile-s"><strong>${nomAffiche(x)}</strong><span class="petit texte-2">${x.titre}</span>
          <span class="petit">${actif ? "Profil actif" : x.fichier}</span></span></button>`;
      })}</div>
      <p class="petit" id="p-etat" role="status" aria-live="polite"></p></section>
    <div class="grille-2 profil-mise">
      <section class="carte pile" aria-labelledby="t-ident"><h2 id="t-ident">Informations du profil</h2>
        <form id="form-profil" class="pile" novalidate>
          <div class="grille-2 serre"><div class="champ"><label for="p-prenom">Prénom</label><input id="p-prenom" name="prenom" maxlength="40" value="${p.prenom}"></div>
            <div class="champ"><label for="p-nom">Nom (initiale)</label><input id="p-nom" name="nom" maxlength="40" value="${p.nom}"></div></div>
          <div class="champ"><label for="p-titre">Titre du profil</label><input id="p-titre" name="titre" maxlength="80" value="${p.titre}"></div>
          <div class="champ"><label for="p-metier">Métier recherché</label><input id="p-metier" name="metier" maxlength="100" value="${p.metier}" aria-describedby="p-metier-aide">
            <span class="aide" id="p-metier-aide">Repris dans « Mon matching ».</span></div>
          <div class="grille-2 serre"><div class="champ"><label for="p-ville">Ville</label><input id="p-ville" name="ville" maxlength="60" value="${p.ville}"></div>
            <div class="champ"><label for="p-region">Région souhaitée</label><select id="p-region" name="region"><option value="">Indifférent</option>${p.region ? html`<option value="${p.region}" selected>${p.region}</option>` : ""}</select></div></div>
          <div class="champ"><label for="p-contrat">Contrat souhaité</label><select id="p-contrat" name="contrat"><option value="">Indifférent</option>${p.contrat ? html`<option value="${p.contrat}" selected>${p.contrat}</option>` : ""}</select></div>
          <div class="champ"><label for="p-formations">Formation (une ligne par diplôme)</label><textarea id="p-formations" name="formations" rows="3" maxlength="800">${p.formations.join("\n")}</textarea></div>
          <div class="champ"><label for="p-experiences">Expériences (une ligne par poste)</label><textarea id="p-experiences" name="experiences" rows="3" maxlength="800">${p.experiences.join("\n")}</textarea>
            <span class="aide">Formation et expérience ne sont pas des critères du moteur : les annonces des sources ne les renseignent pas.</span></div>
          <div class="ligne"><button type="submit" class="bouton bouton-primaire">Enregistrer</button>
            <button type="button" class="bouton bouton-discret" id="p-annuler" ${p.modifie ? "" : html`disabled`}>Revenir aux informations du CV</button></div>
          <p class="petit" id="p-form-etat" role="status" aria-live="polite"></p>
        </form></section>
      <section class="carte pile" aria-labelledby="t-comp-p"><div class="ligne-entre"><h2 id="t-comp-p">Mes compétences</h2><span class="compteur-titre">${p.competences.length}</span></div>
        <div id="p-comp">${blocCompetences(p)}</div>
        <div class="ligne"><a class="bouton bouton-primaire" href="#/matching?lancer=1">Lancer mes recommandations ${icone("fleche", 16)}</a>
          <a class="bouton bouton-secondaire" href="#/matching">Modifier dans Mon matching</a><a class="bouton bouton-discret" href="#/candidat/cv">Voir mon CV</a></div>
      </section></div>`);
  remplirListes(p);
  zone().querySelector(".choix-profils").addEventListener("click", async (e) => {
    const b = e.target.closest("[data-profil]");
    if (!b || b.dataset.profil === p.code) return;
    activer(b.dataset.profil);
    annoncer(`Profil ${nomAffiche(profil())} activé.`);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
  const form = document.getElementById("form-profil");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const f = form.elements;
    modifierIdentite({ prenom: f.prenom.value.trim(), nom: f.nom.value.trim(), titre: f.titre.value.trim(), metier: f.metier.value.trim(),
      ville: f.ville.value.trim(), region: f.region.value, contrat: f.contrat.value, formations: lignes(f.formations.value), experiences: lignes(f.experiences.value) });
    document.getElementById("p-form-etat").textContent = "Profil enregistré sur cet appareil.";
    document.getElementById("p-annuler").disabled = !profil().modifie;
    annoncer("Profil enregistré.");
  });
  document.getElementById("p-annuler").addEventListener("click", () => {
    const b = PROFILS_FICTIFS[p.code];
    modifierIdentite(Object.fromEntries(["prenom", "nom", "titre", "metier", "ville", "region", "contrat", "formations", "experiences"].map((k) => [k, b[k]])));
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  });
  initialiserCompetences(ctx, p, () => {
    const q = profil();
    monter(document.getElementById("p-comp"), blocCompetences(q));
    const c = zone().querySelector(".compteur-titre");
    if (c) c.textContent = String(q.competences.length);
  });
  document.getElementById("p-comp").addEventListener("click", (e) => {
    const b = e.target.closest("[data-retirer]");
    if (!b) return;
    const q = profil();
    definirCompetences(q.competences.filter(([sid]) => sid !== b.dataset.retirer), "modifiee");
    const r = profil();
    monter(document.getElementById("p-comp"), blocCompetences(r));
    zone().querySelector(".compteur-titre").textContent = String(r.competences.length);
    annoncer("Compétence retirée du profil.");
  });
}

async function remplirListes(p) {
  let ref;
  try { ref = await api.referentiels(); } catch { return; }   // listes réduites à la valeur actuelle si l'API est absente
  const region = document.getElementById("p-region");
  const contrat = document.getElementById("p-contrat");
  if (!region || !contrat) return;
  monter(region, html`<option value="">Indifférent</option>${ref.regions.map((r) => html`<option value="${r}" ${r === p.region ? html`selected` : ""}>${r}</option>`)}`);
  monter(contrat, html`<option value="">Indifférent</option>${ref.contrats.map((c) => html`<option value="${c}" ${c === p.contrat ? html`selected` : ""}>${c}</option>`)}`);
}

function blocCompetences(p) {
  if (!p.competences_source) return html`<p class="petit texte-2" id="p-comp-etat">Analyse du CV fictif par l'extraction V7…</p>`;
  const origine = p.competences_source === "cv" ? "extraites du CV par l'extraction V7 (propositions, à vérifier)" : "modifiées par vous";
  return html`<p class="petit texte-2">Compétences ${origine}. Retirez celles qui ne vous correspondent pas ; ajoutez-en depuis Mon matching.</p>
    ${p.competences.length ? html`<div class="puces">${p.competences.map(([sid, lib]) => html`<button type="button" class="puce puce-acquise puce-retirable" data-retirer="${sid}" aria-label="Retirer ${lib}">${lib}<span aria-hidden="true">×</span></button>`)}</div>`
      : html`<p class="petit">Aucune compétence : ajoutez-en depuis Mon matching.</p>`}`;
}

async function initialiserCompetences(ctx, p, rafraichir) {
  if (p.competences_source) return;
  try { await assurerCompetences(p.code); } catch (e) {
    const z = document.getElementById("p-comp-etat");
    if (z && ctx.actuelle()) monter(z, html`<span class="erreur">CV non analysé : ${e.message}</span> Le moteur V7 doit être disponible ; les compétences peuvent aussi être choisies dans Mon matching.`);
    return;
  }
  if (ctx.actuelle()) rafraichir();
}

// ── Mon CV ──
function afficherCv(ctx) {
  const p = profil();
  monter(zone(), html`
    <header><span class="surtitre">Mon CV</span><h1>Le CV de <span class="accent">${p.prenom || "votre profil"}</span></h1>
      <p class="intro">Le CV fictif associé au profil, son contenu repris dans le profil, et son analyse par le moteur enrichi V7.3.1.</p></header>
    ${enteteProfil(p)}
    <div class="grille-2">
      <section class="carte pile" aria-labelledby="t-fichier"><h2 id="t-fichier">Fichier du CV</h2>
        <p>${icone("document", 20)} <strong>${p.fichier}</strong> <span class="petit texte-2" id="cv-format"></span></p>
        <div class="ligne"><button type="button" class="bouton bouton-secondaire" id="cv-ouvrir">Ouvrir le CV</button><button type="button" class="bouton bouton-discret" id="cv-telecharger">Télécharger</button></div>
        <p class="petit" id="cv-etat" role="status" aria-live="polite"></p>
        <p class="petit texte-2">Document de test : personne, coordonnées et employeurs fictifs. Le fichier est servi par l'API locale.</p>
        <h3>Repris dans le profil</h3>
        <p class="petit"><strong>Formation</strong></p><ul class="petit">${p.formations.map((l) => html`<li>${l}</li>`)}</ul>
        <p class="petit"><strong>Expériences</strong></p><ul class="petit">${p.experiences.map((l) => html`<li>${l}</li>`)}</ul>
        <p><a href="#/candidat/profil">Modifier ces informations</a></p></section>
      <section class="carte pile" aria-labelledby="t-analyse"><h2 id="t-analyse">Analyse par l'extraction V7</h2>
        <p class="petit texte-2">Même parcours qu'un CV importé dans Mon matching : le fichier est lu en mémoire par l'API locale, rien n'est conservé côté serveur.</p>
        <div class="ligne"><button type="button" class="bouton bouton-primaire" id="cv-analyser">Analyser le CV</button></div>
        <div id="cv-resultat" aria-live="polite"></div></section>
    </div>
    <section class="carte pile-s" aria-labelledby="t-autre-cv"><h2 id="t-autre-cv">Importer un autre CV</h2>
      <p class="texte-2">Votre propre CV (PDF texte, DOCX ou TXT) s'analyse dans Mon matching, sans être enregistré.</p>
      <div class="ligne"><a class="bouton bouton-secondaire" href="#/matching">Importer dans Mon matching</a></div></section>`);
  let format = null;
  api.cvDemo().then((l) => { const c = l.find((x) => x.code === p.code); if (c) { format = c.format; document.getElementById("cv-format").textContent = `(${c.format.toUpperCase()})`; } }).catch(() => {});
  async function blob() {
    const etat = document.getElementById("cv-etat");
    try {
      const contenu = await api.fichierCvDemo(p.code);
      const type = format === "docx" ? "application/vnd.openxmlformats-officedocument.wordprocessingml.document" : "application/pdf";
      return URL.createObjectURL(new Blob([contenu], { type }));
    } catch (e) { etat.textContent = `CV indisponible : ${e.message}`; return null; }
  }
  document.getElementById("cv-ouvrir").addEventListener("click", async () => {
    const url = await blob();
    if (url) { window.open(url, "_blank", "noopener"); document.getElementById("cv-etat").textContent = "CV ouvert dans un nouvel onglet."; }
  });
  document.getElementById("cv-telecharger").addEventListener("click", async () => {
    const url = await blob();
    if (!url) return;
    const a = document.createElement("a");
    a.href = url; a.download = `${p.code}_cv_fictif.${format || "pdf"}`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  });
  document.getElementById("cv-analyser").addEventListener("click", async () => {
    const z = document.getElementById("cv-resultat");
    monter(z, zoneChargement("Analyse du CV par l'extraction V7…", "liste", 3));
    let r;
    try { r = await extraireCompetencesCv(p.code); } catch (e) {
      if (ctx.actuelle()) monter(z, messageErreurApi(e));
      return;
    }
    if (!ctx.actuelle()) return;
    const metier = r.metiers_proposes[0];
    monter(z, html`<div class="pile-s propositions-cv">
      <p>Métier : ${metier ? html`<strong>${metier.libelle}</strong> <span class="petit texte-2">(fiche ROME ${metier.code_rome})</span>` : html`<span class="texte-2">aucun intitulé reconnu dans le référentiel ROME</span>`}</p>
      <p>Compétences citées dans le CV (${r.competences.length}) : décochez celles à ne pas retenir.</p>
      <div class="grille-cases">${r.competences.map((c) => html`<label class="champ-case" title="Terme reconnu : ${c.preuve}"><input type="checkbox" name="cvp" value="${c.skill_id}" data-lib="${c.libelle}" checked>${c.libelle}</label>`)}</div>
      ${r.lignes_formations || r.lignes_experiences ? html`<p class="petit texte-2">Rubriques lues : ${r.lignes_formations} ligne(s) de formation, ${r.lignes_experiences} ligne(s) d'expérience (texte ni renvoyé ni conservé).</p>` : ""}
      <div class="ligne"><button type="button" class="bouton bouton-primaire" id="cv-appliquer">Mettre à jour les compétences du profil</button></div>
      <p class="petit texte-2">${r.avertissement}</p></div>`);
    document.getElementById("cv-appliquer").addEventListener("click", () => {
      definirCompetences([...z.querySelectorAll("input[name='cvp']:checked")].map((c) => [c.value, c.dataset.lib]), "cv");
      monter(z, html`<p role="status">Compétences du profil mises à jour. <a href="#/matching?lancer=1">Lancer mes recommandations</a></p>`);
    });
  });
}

// ── Mes favoris ──
function afficherFavoris() {
  const p = profil();
  const liste = p.favoris;
  monter(zone(), html`
    <header><span class="surtitre">Mes favoris</span><h1>Offres <span class="accent">enregistrées</span> · ${liste.length}</h1>
      <p class="intro">Les offres que ${p.prenom || "ce profil"} a gardées de côté. Informations enregistrées au moment de l'ajout ; ouvrez la fiche pour les données à jour.</p></header>
    ${enteteProfil(p)}
    ${liste.length ? html`<ul class="pile liste-suivi">${liste.map((f) => html`<li class="carte ligne-suivi">
        <div class="pile-s"><div class="ligne">${badgeContrat(f.contrat)}${f.source ? badgeSource(f.source) : ""}${f.statut ? badgeStatut(f.statut) : ""}</div>
          <h2 class="titre-suivi"><a href="#/offres/${encodeURIComponent(f.id_offre)}">${f.titre}</a></h2>
          <p class="petit texte-2">${[f.entreprise, f.lieu].filter(Boolean).join(" · ") || "Employeur et lieu non renseignés"} · ajoutée le ${dateCourte(f.ajoute) || "—"}</p></div>
        <div class="ligne">${candidature(f.id_offre) ? html`<a class="bouton bouton-discret" href="#/candidat/candidatures">Candidature suivie</a>` : html`<button type="button" class="bouton bouton-discret" data-suivi-fav="${f.id_offre}">Suivre ma candidature</button>`}
          <button type="button" class="bouton bouton-secondaire" data-retirer-fav="${f.id_offre}">Retirer<span class="visuellement-cache"> ${f.titre} des favoris</span></button></div></li>`)}</ul>`
      : message({ type: "vide", titre: "Aucun favori", texte: "Ajoutez une offre avec le bouton cœur depuis la recherche, une fiche offre ou vos recommandations.",
        actions: html`<a class="bouton bouton-secondaire" href="#/offres?statut=active">Rechercher un emploi</a><a class="bouton bouton-discret" href="#/matching">Mon matching</a>` })}`);
  zone().onclick = (e) => {
    const r = e.target.closest("[data-retirer-fav]");
    if (r) { supprimerFavori(r.dataset.retirerFav); annoncer("Favori retiré."); afficherFavoris(); return; }
    const s = e.target.closest("[data-suivi-fav]");
    if (s) {
      const f = profil().favoris.find((x) => x.id_offre === s.dataset.suiviFav);
      if (f) { ajouterCandidature(f); annoncer("Candidature simulée ajoutée au suivi."); afficherFavoris(); }
    }
  };
}

// ── Mes candidatures (simulation) ──
let filtreStatut = "";
function afficherCandidatures() {
  const p = profil();
  const toutes = p.candidatures;
  const liste = filtreStatut ? toutes.filter((c) => c.statut_suivi === filtreStatut) : toutes;
  const n = (s) => toutes.filter((c) => c.statut_suivi === s).length;
  monter(zone(), html`
    <header><span class="surtitre">Mes candidatures</span><h1>Suivi de mes <span class="accent">candidatures</span> · ${toutes.length}</h1>
      <p class="intro">Un carnet de suivi personnel, à partir d'offres réelles du corpus.</p></header>
    ${message({ type: "attention", titre: "Candidatures simulées", texte: "Aucune candidature n'est transmise à un recruteur : vous postulez sur le site d'origine de l'annonce, puis vous notez ici où vous en êtes. " + MENTION_DISPONIBILITE })}
    ${enteteProfil(p)}
    <div class="puces filtres-suivi" role="group" aria-label="Filtrer par statut">
      <button type="button" class="chip" data-filtre="" aria-pressed="${String(!filtreStatut)}">Toutes · ${toutes.length}</button>
      ${Object.entries(STATUTS_CANDIDATURE).map(([k, lib]) => html`<button type="button" class="chip" data-filtre="${k}" aria-pressed="${String(filtreStatut === k)}">${lib} · ${n(k)}</button>`)}</div>
    ${liste.length ? html`<ul class="pile liste-suivi">${liste.map((c) => html`<li class="carte ligne-suivi">
        <div class="pile-s"><div class="ligne"><span class="badge badge-sans-point statut-suivi statut-${c.statut_suivi}">${STATUTS_CANDIDATURE[c.statut_suivi]}</span>${badgeContrat(c.contrat)}<span class="badge badge-sans-point badge-demo">Simulation</span></div>
          <h2 class="titre-suivi"><a href="#/offres/${encodeURIComponent(c.id_offre)}">${c.titre}</a></h2>
          <p class="petit texte-2">${[c.entreprise, c.lieu].filter(Boolean).join(" · ") || "Employeur et lieu non renseignés"} · suivi créé le ${dateCourte(c.creee) || "—"}${c.modifiee !== c.creee ? html`, modifié le ${dateCourte(c.modifiee)}` : ""}</p></div>
        <div class="pile-s suivi-edition">
          <div class="champ"><label for="st-${c.id_offre}">Statut</label><select id="st-${c.id_offre}" data-statut="${c.id_offre}">${Object.entries(STATUTS_CANDIDATURE).map(([k, lib]) => html`<option value="${k}" ${k === c.statut_suivi ? html`selected` : ""}>${lib}</option>`)}</select></div>
          <div class="champ"><label for="no-${c.id_offre}">Note personnelle</label><textarea id="no-${c.id_offre}" data-note="${c.id_offre}" rows="2" maxlength="500" placeholder="ex. relance prévue le…">${c.note}</textarea></div>
          <div class="ligne"><button type="button" class="bouton bouton-discret" data-supprimer="${c.id_offre}">Supprimer le suivi<span class="visuellement-cache"> de ${c.titre}</span></button></div></div></li>`)}</ul>`
      : message({ type: "vide", titre: toutes.length ? "Aucune candidature avec ce statut" : "Aucune candidature suivie",
        texte: toutes.length ? "Choisissez un autre statut." : "Depuis une fiche offre ou vos favoris, choisissez « Suivre ma candidature ».",
        actions: toutes.length ? "" : html`<a class="bouton bouton-secondaire" href="#/candidat/favoris">Mes favoris</a><a class="bouton bouton-discret" href="#/offres?statut=active">Rechercher un emploi</a>` })}`);
  const z = zone();
  z.onclick = (e) => {
    const f = e.target.closest("[data-filtre]");
    if (f) { filtreStatut = f.dataset.filtre; afficherCandidatures(); return; }
    const s = e.target.closest("[data-supprimer]");
    if (!s) return;
    if (s.dataset.confirmer !== "1") {   // deux clics : la suppression du suivi n'a pas d'annulation
      s.dataset.confirmer = "1";
      s.textContent = "Confirmer la suppression";
      s.classList.add("bouton-danger");
      return;
    }
    supprimerCandidature(s.dataset.supprimer);
    annoncer("Suivi supprimé.");
    afficherCandidatures();
  };
  z.onchange = (e) => {
    const st = e.target.closest("[data-statut]");
    if (st) { modifierCandidature(st.dataset.statut, { statut_suivi: st.value }); annoncer(`Statut : ${STATUTS_CANDIDATURE[st.value]}.`); afficherCandidatures(); return; }
    const no = e.target.closest("[data-note]");
    if (no) { modifierCandidature(no.dataset.note, { note: no.value }); annoncer("Note enregistrée."); }
  };
}

// ── Paramètres et aide ──
function afficherAide() {
  const p = profil();
  const persistant = stockagePersistant();
  const recap = Object.keys(PROFILS_FICTIFS).map((code) => profil(code));
  monter(zone(), html`
    <header><span class="surtitre">Paramètres et aide</span><h1>Comment fonctionne <span class="accent">WORKREPÈRE</span> ?</h1></header>
    <div class="grille-2">
      <section class="carte pile-s" aria-labelledby="t-fonct"><h2 id="t-fonct">Le parcours candidat</h2>
        <ol class="pile-s">
          <li><strong>Mon profil</strong> : un des quatre CV fictifs, modifiable.</li>
          <li><strong>Mon CV</strong> : le CV est analysé par l'extraction V7 ; ses compétences alimentent le profil.</li>
          <li><strong>Mon matching</strong> : le moteur enrichi V7.3.1 classe jusqu'à 5 offres et explique chaque score.</li>
          <li><strong>Mes favoris</strong> : les offres gardées de côté, depuis la recherche, une fiche ou le matching.</li>
          <li><strong>Mes candidatures</strong> : un suivi simulé (envoyée, en attente, entretien, refusée, acceptée).</li>
        </ol></section>
      <section class="carte pile-s" aria-labelledby="t-limites"><h2 id="t-limites">Limites à connaître</h2>
        <ul class="pile-s">
          <li>Le corpus vient surtout de la fonction publique : il ne représente pas tout le marché.</li>
          <li>« Active » signifie active à la date de référence de la source : ${MENTION_DISPONIBILITE.toLowerCase()}</li>
          <li>Le score mesure une compatibilité avec les informations disponibles ; il ne prédit pas une embauche.</li>
          <li>L'extraction des compétences d'un CV propose, elle peut oublier ou se tromper : vérifiez toujours.</li>
          <li>Aucun compte, aucune candidature transmise : l'espace candidat est une démonstration.</li>
        </ul><p><a href="#/methodologie">Sources et méthodologie</a></p></section>
    </div>
    <section class="carte pile" aria-labelledby="t-donnees"><h2 id="t-donnees">Données de démonstration</h2>
      <p>${persistant ? "Enregistrées dans le stockage local de ce navigateur (localStorage), sur cet appareil seulement. Rien n'est envoyé à un serveur." : "Le navigateur refuse le stockage local : les données de démonstration seront perdues au rechargement."}</p>
      <div class="tableau-boite" tabindex="0" role="region" aria-label="Données par profil"><table class="tableau"><caption>Données conservées par profil fictif</caption>
        <thead><tr><th scope="col">Profil</th><th scope="col" class="nombre">Compétences</th><th scope="col" class="nombre">Favoris</th><th scope="col" class="nombre">Candidatures</th><th scope="col">Modifié</th></tr></thead>
        <tbody>${recap.map((x) => html`<tr><th scope="row">${nomAffiche(x)}${x.code === p.code ? " (actif)" : ""}</th><td class="nombre">${nombre(x.competences.length)}</td><td class="nombre">${nombre(x.favoris.length)}</td><td class="nombre">${nombre(x.candidatures.length)}</td><td>${x.modifie || x.competences_source === "modifiee" ? "oui" : "non"}</td></tr>`)}</tbody></table></div>
      <div class="ligne"><button type="button" class="bouton bouton-secondaire" id="a-profil">Réinitialiser le profil actif</button>
        <button type="button" class="bouton bouton-secondaire bouton-danger-contour" id="a-tout">Réinitialiser toutes les données de démonstration</button></div>
      <p class="petit" id="a-etat" role="status" aria-live="polite"></p></section>`);
  const confirmer = (b, texte, action) => b.addEventListener("click", () => {
    if (b.dataset.confirmer !== "1") { b.dataset.confirmer = "1"; b.textContent = texte; return; }
    action();
    annoncer("Données de démonstration réinitialisées.");
    afficherAide();
    document.getElementById("a-etat").textContent = "Réinitialisation effectuée.";
  });
  confirmer(document.getElementById("a-profil"), `Confirmer : effacer favoris, candidatures et modifications de ${nomAffiche(p)}`, () => reinitialiserProfil());
  confirmer(document.getElementById("a-tout"), "Confirmer : effacer les données des 4 profils", () => reinitialiserTout());
}
