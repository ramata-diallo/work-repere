// Écran 07 — Métiers & compétences (#/metiers). Catalogue autonome des 1 923 fiches du référentiel ROME, servi page
// par page par l'API (GET /api/metiers-rome : recherche par code, intitulé ou appellation ; filtres domaine et
// présence d'annonces), compétences détectées (GET /api/indicateurs) et couverture ROME (GET /api/couverture-rome).
// La recherche par appellation trouve des fiches : elle ne rattache aucune annonce à un code.
import { html, monter, nombre } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { kpi, barres, zoneChargement, messageErreurApi, message, mentionSource, pagination } from "../composants.js";

const TAILLE = 24;

export async function afficher(ctx, { espace = "candidat" } = {}) {
  monter(ctx.app, gabaritAppli({ espace, actif: "#/metiers", fil: [["Explorer", null], ["Métiers & compétences"]] }, html`
    <header><span class="surtitre">Explorer · Métiers & compétences</span><h1>Découvrez les <span class="accent">métiers</span>.</h1>
      <p class="intro">Chaque fiche du référentiel ROME décrit un métier en général : définition, accès, compétences, mobilités. Elle est consultable même sans annonce associée.</p></header>
    <div id="kpi">${zoneChargement("Chargement…", "kpi", 3)}</div>
    <div class="grille-2">
      <section class="carte pile" aria-labelledby="t-code"><h2 id="t-code">Ouvrir une fiche par son code</h2>
        <form id="form-code" class="pile-s" novalidate>
          <div class="champ"><label for="code-rome">Code ROME</label>
            <input id="code-rome" name="code" maxlength="5" placeholder="ex. K1302, M1607" autocomplete="off" aria-describedby="code-rome-aide code-rome-err">
            <span class="aide" id="code-rome-aide">Toutes les fiches du référentiel ROME v62 sont accessibles par leur code, avec ou sans annonce.</span>
            <span class="erreur" id="code-rome-err"></span></div>
          <div><button type="submit" class="bouton bouton-primaire">Ouvrir la fiche</button></div>
        </form></section>
      <section class="carte" aria-labelledby="t-comp" id="zone-comp">${zoneChargement("Chargement…", "liste", 5)}</section>
    </div>
    <section class="carte pile" aria-labelledby="t-liste"><div class="carte-entete"><h2 id="t-liste">Catalogue des métiers</h2>
      <p>Toutes les fiches du référentiel ROME v62, avec ou sans annonce associée.</p></div>
      <form id="form-catalogue" class="filtres-obs" role="search" aria-label="Rechercher dans le catalogue des métiers">
        <div class="champ"><label for="filtre-metier">Rechercher un métier</label>
          <input id="filtre-metier" name="q" type="search" value="${etatInitial(ctx).q}" placeholder="ex. fauconnier, aide-soignant, K13" autocomplete="off" aria-describedby="filtre-aide" aria-controls="zone-liste">
          <span class="aide" id="filtre-aide">Par code, intitulé de fiche ou appellation (14 000 intitulés d'emploi), sans tenir compte des accents.</span></div>
        <div class="champ"><label for="filtre-domaine">Domaine professionnel</label><select id="filtre-domaine" name="domaine"><option value="">Tous les domaines</option></select></div>
        <div class="champ"><label for="filtre-offres">Annonces associées</label><select id="filtre-offres" name="offres">
          <option value="">Toutes les fiches</option><option value="avec">Avec au moins une annonce</option><option value="sans">Sans annonce</option></select></div>
      </form>
      <p class="petit texte-2" id="compte-metiers" role="status"></p>
      <div id="zone-liste">${zoneChargement("Chargement du catalogue…", "liste", 6)}</div>
      <p class="petit texte-2">Annonces natives : code ROME fourni par la source. Annonces déduites : code estimé à partir du libellé métier de la source (valeur déduite). Une appellation trouvée ne rattache aucune annonce à la fiche.</p>
    </section>`));

  document.getElementById("form-code").addEventListener("submit", (e) => {
    e.preventDefault();
    const champ = document.getElementById("code-rome");
    const code = champ.value.trim().toUpperCase();
    const ok = /^[A-N]\d{4}$/.test(code);
    champ.setAttribute("aria-invalid", ok ? "false" : "true");
    document.getElementById("code-rome-err").textContent = ok ? "" : "Un code ROME s'écrit avec une lettre (A à N) et 4 chiffres, ex. K1302.";
    if (!ok) { champ.focus(); return; }
    window.location.hash = `#/metiers/${code}`;
  });
  charger(ctx);
  catalogue(ctx);
  return "Métiers & compétences";
}

function etatInitial(ctx) {
  const page = Number.parseInt(ctx.query.get("page") || "1", 10);
  return { q: ctx.query.get("q") || "", domaine: ctx.query.get("domaine") || "", offres: ctx.query.get("offres") || "",
    page: Number.isFinite(page) && page >= 1 && page <= 500 ? page : 1 };
}

const lienCatalogue = (etat, page) => {
  const p = new URLSearchParams();
  for (const k of ["q", "domaine", "offres"]) if (etat[k]) p.set(k, etat[k]);
  if (page > 1) p.set("page", String(page));
  return `#/metiers${p.toString() ? "?" + p : ""}`;
};

async function catalogue(ctx) {
  const etat = etatInitial(ctx);
  const form = document.getElementById("form-catalogue");
  form.elements.offres.value = ["avec", "sans"].includes(etat.offres) ? etat.offres : "";
  api.domainesRome().then((d) => {
    if (!ctx.actuelle()) return;
    const groupes = {};
    d.domaines.forEach((x) => { (groupes[x.code[0]] = groupes[x.code[0]] || []).push(x); });
    monter(form.elements.domaine, html`<option value="">Tous les domaines</option>${Object.entries(groupes).map(([lettre, liste]) => html`<optgroup label="Grand domaine ${lettre}"><option value="${lettre}">Tout le grand domaine ${lettre}</option>${liste.map((x) => html`<option value="${x.code}">${x.code} · ${x.libelle}</option>`)}</optgroup>`)}`);
    form.elements.domaine.value = etat.domaine;
  }).catch(() => { /* filtre de domaine facultatif : la liste reste utilisable sans lui */ });

  const dessiner = async () => {
    history.replaceState(null, "", lienCatalogue(etat, etat.page));
    const zone = document.getElementById("zone-liste");
    zone.setAttribute("aria-busy", "true");
    let r;
    try {
      r = await api.catalogueRome({ q: etat.q.trim().length >= 2 ? etat.q.trim() : null, domaine: etat.domaine || null, offres: etat.offres || null, page: etat.page, taille: TAILLE });
    } catch (e) {
      if (e.annulee || !ctx.actuelle()) return;
      zone.removeAttribute("aria-busy");
      monter(zone, messageErreurApi(e));
      return;
    }
    if (!ctx.actuelle()) return;
    zone.removeAttribute("aria-busy");
    const pages = Math.max(1, Math.ceil(r.total / TAILLE));
    document.getElementById("compte-metiers").textContent = `${nombre(r.total)} fiche${r.total > 1 ? "s" : ""} sur ${nombre(r.fiches_referentiel)}${pages > 1 ? ` · page ${etat.page} sur ${pages}` : ""}`;
    monter(zone, r.metiers.length
      ? html`<ul class="liste-metiers liste-catalogue">${r.metiers.map((m) => html`<li><a href="#/metiers/${m.code_rome}">
          <span class="code">${m.code_rome}</span><span class="pile-xs"><span class="intitule">${m.libelle_rome}</span>
          <span class="petit texte-2">${m.domaine_professionnel || ""}</span>
          ${m.correspondance === "appellation" ? html`<span class="petit">Appellation : ${m.appellations_correspondantes.join(" · ")}${m.appellations_correspondantes_total > m.appellations_correspondantes.length ? ` (+${m.appellations_correspondantes_total - m.appellations_correspondantes.length})` : ""}</span>` : ""}
          <span class="petit">${m.offres_natives || m.offres_deduites ? html`${m.offres_natives ? `${nombre(m.offres_natives)} annonce${m.offres_natives > 1 ? "s" : ""} native${m.offres_natives > 1 ? "s" : ""}` : ""}${m.offres_natives && m.offres_deduites ? " · " : ""}${m.offres_deduites ? `${nombre(m.offres_deduites)} annonce${m.offres_deduites > 1 ? "s" : ""} déduite${m.offres_deduites > 1 ? "s" : ""}` : ""}` : html`<span class="texte-2">Aucune annonce associée</span>`}</span></span></a></li>`)}</ul>
        ${pagination({ page: etat.page, pages, lien: (p) => lienCatalogue(etat, p), libelle: "Pagination du catalogue" })}`
      : message({ type: "vide", titre: "Aucune fiche trouvée", texte: etat.q.trim().length === 1 ? "Saisissez au moins deux caractères." : "Essayez un autre mot, retirez un filtre, ou ouvrez directement une fiche par son code ROME." }));
  };

  let minuteur;
  form.addEventListener("input", (e) => {
    if (e.target.name !== "q") return;
    window.clearTimeout(minuteur);
    minuteur = window.setTimeout(() => { etat.q = e.target.value; etat.page = 1; dessiner(); }, 250);
  });
  form.addEventListener("change", (e) => {
    if (!["domaine", "offres"].includes(e.target.name)) return;
    etat[e.target.name] = e.target.value; etat.page = 1; dessiner();
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); window.clearTimeout(minuteur); etat.q = form.elements.q.value; etat.page = 1; dessiner(); });
  dessiner();
}

async function charger(ctx) {
  let ind, couv;
  try { [ind, couv] = await Promise.all([api.indicateurs(), api.couvertureRome()]); } catch (e) {
    if (!ctx.actuelle()) return;
    monter(document.getElementById("kpi"), messageErreurApi(e, { reessayer: "recharger" }));
    monter(document.getElementById("zone-liste"), "");
    monter(document.getElementById("zone-comp"), "");
    document.getElementById("contenu").addEventListener("click", (ev) => { if (ev.target.closest("[data-action='recharger']")) charger(ctx); }, { once: true });
    return;
  }
  if (!ctx.actuelle()) return;
  monter(document.getElementById("kpi"), html`<div class="grille-kpi">
    ${kpi({ libelle: "Fiches métiers", valeur: nombre(couv.referentiel.fiches), accent: true, mention: mentionSource({ source: `Référentiel ${couv.referentiel.version}`, perimetre: `${nombre(couv.referentiel.fiches_avec_offres)} reliées à au moins une annonce`, limite: null }) })}
    ${kpi({ libelle: "Appellations", valeur: nombre(couv.referentiel.appellations), mention: mentionSource({ source: "intitulés d'emploi du référentiel", perimetre: "libellés distincts par fiche", limite: null }) })}
    ${kpi({ libelle: "Annonces rattachées", valeur: nombre(couv.global.offres), mention: mentionSource({ source: "codes natifs + codes déduits validés", perimetre: `${nombre(couv.global.codes_distincts)} codes distincts (${nombre(couv.natif.codes_distincts + couv.deduit.codes_distincts - couv.global.codes_distincts)} communs aux deux)`, limite: null }) })}
    ${kpi({ libelle: "Codes natifs La Bonne Alternance", valeur: nombre(couv.natif.codes_distincts), mention: mentionSource({ source: "code fourni par la source", perimetre: `sur ${nombre(couv.natif.offres)} annonces`, limite: null }) })}
  </div>`);
  monter(document.getElementById("zone-comp"), html`<div class="carte-entete"><h2 id="t-comp">Compétences les plus citées</h2><p>Toutes annonces · sur ${nombre(ind.offres_avec_competence)} avec compétence détectée · distinctes des compétences ROME</p></div>
    ${barres({ titreTableau: "Compétences détectées dans les annonces", colonnes: ["Compétence", "Annonces", "Part"], items: ind.competences.slice(0, 8), denominateur: ind.offres_avec_competence })}`);
}
