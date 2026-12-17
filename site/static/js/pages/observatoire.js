// Écrans 06 Observatoire (#/observatoire) et 05 ter Comprendre le marché (#/employeur/marche) : même composant,
// mêmes données réelles. Agrégats France entière : GET /api/indicateurs. Indicateurs filtrés par région et source :
// comptages côté serveur (GET /api/offres avec taille=1). Départements, mois, métiers, couverture ROME et qualité :
// agrégats en lecture seule de l'API (GET /api/indicateurs/…, /api/couverture-rome), calculés et mis en cache côté
// serveur. La carte (contours officiels des 18 régions) se pilote à la souris, au toucher et au clavier.
import { html, monter, nombre, pourcentage, annoncer } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { kpi, barres, zoneChargement, messageErreurApi, message, mentionSource, couleurSource, badgeFonction } from "../composants.js";
import { REGIONS, CARTOUCHES, VIEWBOX } from "../carte-regions.js";
import { SOURCES, STATUTS } from "../libelles.js";

const ECHELLE = ["var(--wr-map-1)", "var(--wr-map-2)", "var(--wr-map-3)", "var(--wr-map-4)", "var(--wr-map-5)", "var(--wr-map-6)"];

export async function afficher(ctx) {
  const employeur = ctx.chemin.startsWith("/employeur");
  const base = employeur ? "#/employeur/marche" : "#/observatoire";
  const etat = { region: ctx.query.get("region") || "", source: ctx.query.get("source") || "" };
  monter(ctx.app, gabaritAppli({ espace: employeur ? "employeur" : "candidat", actif: base,
    fil: employeur ? [["Employeur", "#/employeur"], ["Comprendre le marché"]] : [["Explorer", null], ["Observatoire"]] }, html`
    <header><span class="surtitre">${employeur ? "Explorer · Comprendre le marché" : "Explorer · Observatoire"}</span>
      <h1>${employeur ? html`Comprenez votre <span class="accent">marché</span>.` : html`Les données de l'emploi, <span class="accent">en clair</span>.`}</h1>
      <p class="intro">Indicateurs calculés sur les annonces réellement collectées${employeur ? ", les mêmes que dans l'observatoire" : ""}. Un volume d'annonces n'est pas une mesure de tension.</p></header>
    <section class="carte" aria-labelledby="t-filtres"><h2 id="t-filtres" class="visuellement-cache">Filtres</h2><div id="zone-filtres">${zoneChargement("Chargement…", "liste", 2)}</div></section>
    <section aria-labelledby="t-filtre-kpi"><h2 id="t-filtre-kpi" class="visuellement-cache">Indicateurs filtrés</h2><div id="zone-kpi" aria-live="polite">${zoneChargement("Chargement des indicateurs…", "kpi", 4)}</div></section>
    <section class="carte pile" aria-labelledby="t-carte"><div class="carte-entete"><h2 id="t-carte">Où sont publiées les annonces ?</h2>
      <p>Sélectionnez une région : clic, toucher, ou touches Tab puis Entrée. Couleurs : France entière, toutes sources. Outre-mer en cartouches, à des échelles différentes.</p></div>
      <div id="zone-carte">${zoneChargement("Chargement de la carte…", "cartes", 1)}</div></section>
    <div class="grille-2" id="zone-analyses">${zoneChargement("Chargement des analyses…", "cartes", 4)}</div>`));

  const contenu = document.getElementById("contenu");
  contenu.addEventListener("click", (e) => { if (e.target.closest("[data-action='recharger']")) window.dispatchEvent(new HashChangeEvent("hashchange")); });

  let ind, ref;
  try { [ind, ref] = await Promise.all([api.indicateurs(), api.referentiels()]); } catch (e) {
    if (!ctx.actuelle()) return titre(employeur);
    ["zone-filtres", "zone-carte", "zone-analyses"].forEach((id) => monter(document.getElementById(id), ""));
    monter(document.getElementById("zone-kpi"), messageErreurApi(e, { reessayer: "recharger" }));
    return titre(employeur);
  }
  if (!ctx.actuelle()) return titre(employeur);
  if (etat.region && !ref.regions.includes(etat.region)) etat.region = "";
  if (etat.source && !ref.sources.includes(etat.source)) etat.source = "";

  dessinerFiltres(ctx, ref, etat, base, ind);
  dessinerCarte(ctx, ind, etat, base);
  dessinerAnalyses(ctx, ind);
  majFiltre(ctx, ind, etat);
  return titre(employeur);
}

const titre = (employeur) => (employeur ? "Comprendre le marché" : "Observatoire");

function dessinerFiltres(ctx, ref, etat, base, ind) {
  monter(document.getElementById("zone-filtres"), html`<form class="filtres-obs" id="form-obs">
    <div class="champ"><label for="obs-region">Région</label><select id="obs-region" name="region"><option value="">France entière</option>${ref.regions.map((r) => html`<option value="${r}" ${r === etat.region ? html`selected` : ""}>${r}</option>`)}</select></div>
    <div class="champ"><label for="obs-source">Source</label><select id="obs-source" name="source"><option value="">Toutes les sources</option>${ref.sources.map((s) => html`<option value="${s}" ${s === etat.source ? html`selected` : ""}>${SOURCES[s] ? SOURCES[s].nom : s}</option>`)}</select></div>
    <div class="champ"><span class="libelle">Métier · Période</span><span class="ligne"><span class="chip chip-sans-donnee">Métier</span><span class="chip chip-sans-donnee">Période</span>${badgeFonction("bientot")}</span><span class="petit texte-2">Filtres non proposés : la carte et les indicateurs filtrés ne les prennent pas en charge.</span></div>
    <button type="button" class="bouton bouton-secondaire" id="obs-reinit">Réinitialiser</button>
  </form>`);
  const form = document.getElementById("form-obs");
  form.addEventListener("change", () => { etat.region = form.elements.region.value; etat.source = form.elements.source.value; appliquer(ctx, ind, etat, base); });
  document.getElementById("obs-reinit").addEventListener("click", () => { form.elements.region.value = ""; form.elements.source.value = ""; etat.region = ""; etat.source = ""; appliquer(ctx, ind, etat, base); });
}

function appliquer(ctx, ind, etat, base) {
  const p = new URLSearchParams();
  if (etat.region) p.set("region", etat.region);
  if (etat.source) p.set("source", etat.source);
  history.replaceState(null, "", `${base}${p.toString() ? "?" + p : ""}`);   // conserve l'état sans recharger la page
  const sel = document.getElementById("obs-region");
  if (sel && sel.value !== etat.region) sel.value = etat.region;
  document.querySelectorAll("[data-region]").forEach((el) => el.setAttribute("aria-pressed", String(el.dataset.region === etat.region)));
  majPanneau(ind, etat);
  majFiltre(ctx, ind, etat);
}

async function majFiltre(ctx, ind, etat) {
  const zone = document.getElementById("zone-kpi");
  const totalAvecRegion = ind.par_region.reduce((s, r) => s + r.offres, 0);
  const sansRegion = ind.offres - totalAvecRegion;
  const portee = [etat.region || "France entière", etat.source ? SOURCES[etat.source].nom : "toutes sources"].join(" · ");
  monter(zone, zoneChargement("Mise à jour des indicateurs filtrés…", "kpi", 4));
  let n, actives, denom;
  try {
    const filtre = { region: etat.region || null, source: etat.source || null };
    [n, actives, denom] = await Promise.all([
      etat.region || etat.source ? api.compter(filtre, "obs-n") : Promise.resolve(ind.offres),
      api.compter({ ...filtre, statut: "active" }, "obs-actives"),
      etat.source && etat.region ? api.compter({ source: etat.source }, "obs-denom") : Promise.resolve(null),
    ]);
  } catch (e) {
    if (!e.annulee && ctx.actuelle()) monter(zone, messageErreurApi(e, { reessayer: "recharger" }));
    return;
  }
  if (!ctx.actuelle()) return;
  const rang = etat.region && !etat.source ? ind.par_region.findIndex((r) => r.valeur === etat.region) + 1 : 0;
  const part = !etat.region ? null : etat.source ? pourcentage(n, denom) : pourcentage(n, totalAvecRegion);
  const filtre = Boolean(etat.region || etat.source);
  const marque = filtre ? html`<span class="badge badge-sans-point badge-exemple">Filtré</span>` : null;
  monter(zone, html`<div class="grille-kpi">
    ${kpi({ libelle: `Annonces · ${portee}`, valeur: nombre(n), accent: true, etiquette: marque, mention: mentionSource({ source: filtre ? "comptage API" : "GET /api/indicateurs", perimetre: "annonces recensées", limite: null }) })}
    ${kpi({ libelle: "Actives à la date source", valeur: nombre(actives), etiquette: marque, mention: mentionSource({ source: "statut observé par source", perimetre: pourcentage(actives, n) + " de la sélection", limite: null }) })}
    ${part ? kpi({ libelle: etat.source ? "Part dans la source" : "Part des annonces localisées", valeur: part, etiquette: html`<span class="badge badge-sans-point badge-exemple">Filtré</span>`, mention: mentionSource({ source: "comptage API", perimetre: etat.source ? `sur ${nombre(denom)} annonces ${SOURCES[etat.source].nom}` : `sur ${nombre(totalAvecRegion)} annonces avec région`, limite: null }) }) : ""}
    ${rang ? kpi({ libelle: "Rang national", valeur: `${rang}ᵉ`, etiquette: html`<span class="badge badge-sans-point badge-exemple">Filtré</span>`, mention: mentionSource({ source: "GET /api/indicateurs", perimetre: `parmi ${ind.par_region.length} régions représentées`, limite: null }) }) : ""}
    ${!filtre ? kpi({ libelle: "Sans région renseignée", valeur: pourcentage(sansRegion, ind.offres), mention: mentionSource({ source: "GET /api/indicateurs", perimetre: `${nombre(sansRegion)} annonces absentes de la carte`, limite: null }) }) : ""}
    ${filtre ? kpi({ libelle: "France entière", valeur: nombre(ind.offres), etiquette: html`<span class="badge badge-sans-point badge-bientot">Global</span>`, mention: mentionSource({ source: "annonces recensées", perimetre: pourcentage(sansRegion, ind.offres) + " sans région", limite: null }) }) : ""}
  </div>${mentionSource({ limite: ind.limites })}`);
}

function dessinerCarte(ctx, ind, etat, base) {
  const valeurs = Object.fromEntries(ind.par_region.map((r) => [r.valeur, r.offres]));
  const tri = [...ind.par_region].map((r) => r.offres).sort((a, b) => a - b);
  const classe = (v) => {
    if (v === undefined) return "var(--wr-map-na)";
    const rangRel = tri.indexOf(v) / Math.max(1, tri.length - 1);
    return ECHELLE[Math.min(ECHELLE.length - 1, Math.floor(rangRel * ECHELLE.length))];
  };
  const libelleRegion = (nom) => `${nom}, ${valeurs[nom] !== undefined ? nombre(valeurs[nom]) + " annonces" : "valeur non chargée"}`;
  const totalAvecRegion = ind.par_region.reduce((s, r) => s + r.offres, 0);
  monter(document.getElementById("zone-carte"), html`<div class="carte-france">
    <div class="pile-s">
      <div class="svg-boite" id="boite-carte">
        <svg viewBox="${VIEWBOX}" role="group" aria-label="Carte des annonces par région : 13 régions métropolitaines et 5 régions d'outre-mer en cartouches">
          ${CARTOUCHES.map((c) => html`<rect class="cartouche" x="${c.x}" y="${c.y}" width="${c.l}" height="${c.h}" rx="6" aria-hidden="true"></rect><text class="cartouche-nom" x="${c.x + 6}" y="${c.y + 13}" aria-hidden="true">${(REGIONS.find((r) => r.code === c.code) || {}).nom}</text>`)}
          ${REGIONS.map((r) => html`<path class="region" d="${r.d}" fill="${classe(valeurs[r.nom])}" tabindex="0" role="button" data-region="${r.nom}" aria-pressed="${r.nom === etat.region ? "true" : "false"}" aria-label="${libelleRegion(r.nom)}"></path>`)}
        </svg>
        <div class="infobulle" id="infobulle" role="tooltip" hidden></div>
      </div>
      <div class="legende-carte" aria-hidden="true"><span><span class="pastille" style="background:var(--wr-map-1)"></span>Faible volume</span><span><span class="pastille" style="background:var(--wr-map-6)"></span>Volume élevé</span><span><span class="pastille" style="background:var(--wr-map-na)"></span>Non chargé (pas zéro)</span></div>
      <p class="mention-source">Agrégats par région, aucune position individuelle. Contours administratifs officiels (Etalab 2025, simplifiés, Licence Ouverte). ${nombre(ind.offres - totalAvecRegion)} annonces sans région ne sont pas cartographiées, dont celles des collectivités d'outre-mer (Saint-Martin, Polynésie française…), qui ne sont pas des régions.</p>
      <details class="donnees"><summary>Voir les données</summary><div class="tableau-boite" tabindex="0" role="region" aria-label="Tableau défilant"><table class="tableau"><caption>Annonces recensées par région (France entière, toutes sources)</caption>
        <thead><tr><th scope="col">Région</th><th scope="col" class="nombre">Annonces</th><th scope="col" class="nombre">Part</th></tr></thead>
        <tbody>${ind.par_region.map((r) => html`<tr><th scope="row">${r.valeur}</th><td class="nombre">${nombre(r.offres)}</td><td class="nombre">${pourcentage(r.offres, totalAvecRegion)}</td></tr>`)}</tbody></table></div></details>
    </div>
    <div class="carte pile-s" id="panneau-region" aria-live="polite"></div>
  </div>`);
  majPanneau(ind, etat);

  const boite = document.getElementById("boite-carte");
  const bulle = document.getElementById("infobulle");
  const montrer = (el) => {
    const r = boite.getBoundingClientRect(); const b = el.getBoundingClientRect();
    bulle.textContent = el.getAttribute("aria-label");
    bulle.style.left = `${b.left - r.left + b.width / 2}px`; bulle.style.top = `${b.top - r.top + b.height / 2}px`;
    bulle.hidden = false;
  };
  const cacher = () => { bulle.hidden = true; };
  const choisir = (nom) => { etat.region = etat.region === nom ? "" : nom; appliquer(ctx, ind, etat, base); annoncer(etat.region ? `Région sélectionnée : ${nom}` : "Sélection retirée : France entière"); };
  const zone = document.getElementById("zone-carte");
  zone.addEventListener("click", (e) => { const el = e.target.closest("[data-region]"); if (el) choisir(el.dataset.region); });
  zone.addEventListener("keydown", (e) => {
    const el = e.target.closest("path[data-region]");
    if (e.key === "Escape") { cacher(); return; }
    if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); choisir(el.dataset.region); }
  });
  boite.addEventListener("mouseover", (e) => { const el = e.target.closest("path[data-region]"); if (el) montrer(el); });
  boite.addEventListener("mouseout", (e) => { if (e.target.closest("path[data-region]")) cacher(); });
  boite.addEventListener("focusin", (e) => { const el = e.target.closest("path[data-region]"); if (el) montrer(el); });
  boite.addEventListener("focusout", cacher);
}

async function majPanneau(ind, etat) {
  const zone = document.getElementById("panneau-region");
  if (!zone) return;
  if (!etat.region) {
    monter(zone, html`<span class="surtitre">Région sélectionnée</span><h3>Aucune</h3><p class="texte-2">Sélectionnez une région sur la carte ou dans le filtre pour afficher ses indicateurs.</p>`);
    return;
  }
  const r = ind.par_region.find((x) => x.valeur === etat.region);
  monter(zone, html`<span class="surtitre">Région sélectionnée</span><h3>${etat.region}</h3>
    <p><strong class="kpi-valeur" style="font-size:1.75rem">${r ? nombre(r.offres) : "—"}</strong> annonces recensées (toutes sources)</p>
    <a class="bouton bouton-primaire" href="#/offres?region=${encodeURIComponent(etat.region)}${etat.source ? `&source=${etat.source}` : ""}">Voir les annonces de la région</a>
    <h4 class="petit">Départements les plus représentés</h4><div id="zone-deps">${zoneChargement("Chargement des départements…", "liste", 3)}</div>`);
  const region = etat.region;
  let deps;
  try { deps = await api.departements({ region }); } catch (e) {
    if (!e.annulee && etat.region === region) monter(document.getElementById("zone-deps"), messageErreurApi(e));
    return;
  }
  const cible = document.getElementById("zone-deps");
  if (!cible || etat.region !== region) return;
  monter(cible, deps.departements.length ? html`${barres({ titreTableau: `Annonces par département (code), ${region}`, colonnes: ["Département", "Annonces", "Part"],
      items: deps.departements.slice(0, 6).map((d) => ({ libelle: `Département ${d.valeur}`, offres: d.offres })), denominateur: deps.offres_avec_departement, couleur: "barres-petrole" })}
    <p class="petit texte-2">Part sur ${nombre(deps.offres_avec_departement)} annonces de la région au département connu · toutes sources. Codes officiels : les noms de département ne figurent pas dans les référentiels locaux.</p>`
    : message({ type: "vide", titre: "Aucun département renseigné", texte: "Les annonces de cette région n'indiquent pas de département." }));
}

function dessinerAnalyses(ctx, ind) {
  const totalAvecRegion = ind.par_region.reduce((s, r) => s + r.offres, 0);
  const totalContrat = ind.par_contrat.reduce((s, r) => s + r.offres, 0);
  const st = ind.statut_a_la_date_de_reference;
  const anneau = (libelle, part, total) => {
    const v = total ? part / total : 0;
    const c = 2 * Math.PI * 16;
    return html`<div class="anneau"><svg viewBox="0 0 42 42" role="img" aria-label="${libelle} : ${pourcentage(part, total)}"><circle cx="21" cy="21" r="16" fill="none" stroke="var(--wr-neutre-fond)" stroke-width="6"></circle>
      <circle cx="21" cy="21" r="16" fill="none" stroke="var(--wr-petrole)" stroke-width="6" stroke-dasharray="${(v * c).toFixed(2)} ${c.toFixed(2)}" transform="rotate(-90 21 21)"></circle></svg>
      <div><strong>${libelle}</strong><p class="petit texte-2">${pourcentage(part, total)} · ${nombre(part)} annonces</p></div></div>`;
  };
  monter(document.getElementById("zone-analyses"), html`
    <section class="carte" aria-labelledby="t-terr"><div class="carte-entete"><h2 id="t-terr">Territoires les plus représentés</h2><p>Annonces avec région connue · France entière</p></div>
      ${barres({ titreTableau: "Annonces par région", colonnes: ["Région", "Annonces", "Part"], items: ind.par_region.slice(0, 6), denominateur: null, couleur: "barres-petrole" })}</section>
    <section class="carte" aria-labelledby="t-src"><div class="carte-entete"><h2 id="t-src">Répartition par source</h2><p>Couleurs réservées à la comparaison des sources · France entière</p></div>
      ${barres({ titreTableau: "Annonces par source", colonnes: ["Source", "Annonces", "Part"], items: ind.par_source.map((s) => ({ libelle: SOURCES[s.valeur] ? SOURCES[s.valeur].nom : s.valeur, offres: s.offres, couleur: couleurSource(s.valeur) })), denominateur: ind.offres })}</section>
    <section class="carte" aria-labelledby="t-statut"><div class="carte-entete"><h2 id="t-statut">Statut à la date de chaque source</h2><p>Recensées ≠ actives · France entière</p></div>
      ${barres({ titreTableau: "Annonces par statut", colonnes: ["Statut", "Annonces", "Part"], items: Object.entries(st).map(([k, v]) => ({ libelle: STATUTS[k] ? STATUTS[k].libelle : k, offres: v })), denominateur: ind.offres })}</section>
    <section class="carte pile-s" aria-labelledby="t-qual"><div class="carte-entete"><h2 id="t-qual">Qualité des données</h2><p>Couverture des champs · France entière · une forte complétude ne garantit pas l'exactitude</p></div>
      ${anneau("Région renseignée", totalAvecRegion, ind.offres)}
      ${anneau("Couverture du contrat", totalContrat, ind.offres)}
      ${anneau("Compétences détectées", ind.offres_avec_competence, ind.offres)}
      <div class="anneau"><svg viewBox="0 0 42 42" role="img" aria-label="Salaire : aucune source"><circle cx="21" cy="21" r="16" fill="none" stroke="var(--wr-map-na)" stroke-width="6" stroke-dasharray="3 3"></circle></svg><div><strong>Salaire</strong><p class="petit texte-2">Aucune source collectée ne le fournit.</p></div></div>
      <div id="zone-qualite">${zoneChargement("Chargement du détail par source…", "liste", 2)}</div></section>
    <section class="carte" aria-labelledby="t-comp"><div class="carte-entete"><h2 id="t-comp">Compétences détectées dans les annonces</h2><p>Sur ${nombre(ind.offres_avec_competence)} annonces avec compétence détectée · distinctes des compétences ROME</p></div>
      ${barres({ titreTableau: "Compétences détectées", colonnes: ["Compétence", "Annonces", "Part"], items: ind.competences.slice(0, 6), denominateur: ind.offres_avec_competence })}
      <p><a href="#/metiers">Voir les métiers et leurs compétences ROME →</a></p></section>
    <section class="carte" aria-labelledby="t-contrat"><div class="carte-entete"><h2 id="t-contrat">Types de contrat</h2><p>Répartition parmi les ${nombre(totalContrat)} annonces au contrat connu · France entière</p></div>
      ${barres({ titreTableau: "Répartition des types de contrat parmi les annonces au contrat connu", colonnes: ["Contrat", "Annonces", "Part"], items: ind.par_contrat, denominateur: totalContrat, libelleDenominateur: `sur ${nombre(totalContrat)} annonces au contrat connu` })}
      <p class="petit texte-2">Couverture du contrat : ${pourcentage(totalContrat, ind.offres)} des annonces (${nombre(totalContrat)} sur ${nombre(ind.offres)}). Aucune part n'est calculée sur l'ensemble du corpus, car le contrat n'est connu que pour une minorité d'annonces.</p></section>
    <section class="carte pile-s" aria-labelledby="t-tend"><div class="carte-entete"><h2 id="t-tend">Tendances des publications</h2><p>Publications par mois et par source</p></div>
      <div id="zone-mois">${zoneChargement("Chargement de la série mensuelle…", "cartes", 1)}</div></section>
    <section class="carte pile-s" aria-labelledby="t-met"><div class="carte-entete"><h2 id="t-met">Métiers recensés</h2><p>Deux nomenclatures, volontairement séparées</p></div>
      <div id="zone-metiers">${zoneChargement("Chargement des volumes par métier…", "liste", 3)}</div>
      <p><a href="#/metiers">Explorer les fiches métiers →</a></p></section>
    <section class="carte pile-s" aria-labelledby="t-rome" style="grid-column:1/-1"><div class="carte-entete"><h2 id="t-rome">Couverture par le référentiel ROME</h2><p>Codes natifs, codes déduits, codes distincts et fiches du référentiel : quatre notions distinctes</p></div>
      <div id="zone-rome">${zoneChargement("Chargement de la couverture ROME…", "kpi", 4)}</div></section>
    <section class="carte encadre-limites pile" aria-labelledby="t-lim" style="grid-column:1/-1"><div class="carte-entete"><h2 id="t-lim">Limites méthodologiques</h2><p>À lire avant d'interpréter un chiffre</p></div>
      <ul>
        <li><strong>Corpus non représentatif.</strong> ${pourcentage((ind.par_source.find((s) => s.valeur === "choisir_service_public") || { offres: 0 }).offres, ind.offres)} des annonces viennent de Choisir le service public.</li>
        <li><strong>Volume ≠ tension.</strong> Beaucoup d'annonces ne veut pas dire difficulté à recruter.</li>
        <li><strong>Recensées ≠ actives.</strong> Le statut est observé à la date propre à chaque source.</li>
        <li><strong>Champs incomplets.</strong> Contrat connu pour ${pourcentage(totalContrat, ind.offres)} des annonces ; aucun salaire.</li>
        <li><strong>Mois incomplets exclus.</strong> La série mensuelle ne retient que les mois terminés à la date de collecte.</li>
      </ul>
      <p><a href="#/methodologie">Sources et méthodologie →</a></p></section>`);
  remplir(ctx, "zone-mois", api.mois(), dessinerMois);
  remplir(ctx, "zone-metiers", Promise.all([api.metiers({ nomenclature: "source", limite: 6 }), api.metiers({ nomenclature: "rome_natif", limite: 6 }), api.metiers({ nomenclature: "rome_deduit", limite: 6 })]), dessinerMetiers);
  remplir(ctx, "zone-rome", api.couvertureRome(), dessinerRome);
  remplir(ctx, "zone-qualite", api.qualite(), dessinerQualite);
}

/** Charge un agrégat et l'affiche dans sa zone ; une erreur reste locale à la zone (les autres s'affichent). */
async function remplir(ctx, id, promesse, dessin) {
  let donnees;
  try { donnees = await promesse; } catch (e) {
    if (ctx.actuelle() && document.getElementById(id)) monter(document.getElementById(id), messageErreurApi(e));
    return;
  }
  if (ctx.actuelle() && document.getElementById(id)) monter(document.getElementById(id), dessin(donnees));
}

const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const libelleMois = (m) => `${MOIS[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;

function dessinerMois(m) {
  const serie = m.mois.slice(-12);                 // 12 derniers mois complets ; la série entière reste dans le tableau
  const max = Math.max(1, ...serie.map((x) => x.offres));
  const largeur = 600, hauteur = 180, pas = largeur / serie.length;
  const anciens = m.mois.length - serie.length;
  return html`<svg class="histogramme" viewBox="0 0 ${largeur} ${hauteur + 34}" role="img" aria-label="Annonces publiées par mois, ${libelleMois(serie[0].valeur)} à ${libelleMois(serie[serie.length - 1].valeur)} : de ${nombre(Math.min(...serie.map((x) => x.offres)))} à ${nombre(max)} par mois. Détail dans le tableau.">
      ${serie.map((x, i) => { const h = Math.max(1, (hauteur * x.offres) / max); return html`<rect x="${(i * pas + pas * 0.15).toFixed(1)}" y="${(hauteur - h).toFixed(1)}" width="${(pas * 0.7).toFixed(1)}" height="${h.toFixed(1)}" rx="3" fill="var(--wr-petrole)"></rect>
      <text x="${(i * pas + pas / 2).toFixed(1)}" y="${hauteur + 16}" text-anchor="middle" class="axe">${MOIS[Number(x.valeur.slice(5, 7)) - 1]}</text>`; })}
      <text x="0" y="${hauteur + 32}" class="axe">${serie[0].valeur.slice(0, 4)}</text><text x="${largeur}" y="${hauteur + 32}" text-anchor="end" class="axe">${serie[serie.length - 1].valeur.slice(0, 4)}</text>
    </svg>
    <details class="donnees"><summary>Voir les données (${m.mois.length} mois)</summary><div class="tableau-boite" tabindex="0" role="region" aria-label="Tableau défilant"><table class="tableau"><caption>Annonces publiées par mois complet, toutes sources</caption>
      <thead><tr><th scope="col">Mois</th><th scope="col" class="nombre">Annonces</th></tr></thead>
      <tbody>${[...m.mois].reverse().map((x) => html`<tr><th scope="row">${libelleMois(x.valeur)}</th><td class="nombre">${nombre(x.offres)}</td></tr>`)}</tbody></table></div></details>
    <p class="petit texte-2">${nombre(m.offres_mois_complets)} annonces sur des mois complets ; ${nombre(m.offres_mois_incomplets)} annonces de mois incomplets écartées ; les annonces sans date de publication ne sont pas comptées. ${anciens ? `${anciens} mois plus anciens, à très faible volume, figurent dans le tableau.` : ""} Un mois terminé n'est pas pour autant collecté de façon exhaustive.</p>`;
}

function dessinerMetiers([source, natif, deduit]) {
  const bloc = (titre, d, avecCode) => html`<h3 class="petit">${titre}</h3>
    ${barres({ titreTableau: `${titre} (${nombre(d.metiers_distincts)} métiers distincts)`, colonnes: ["Métier", "Annonces", "Part"], denominateur: d.offres_renseignees,
      libelleDenominateur: `sur ${nombre(d.offres_renseignees)} annonces concernées`, items: d.metiers.map((x) => ({ libelle: avecCode ? `${x.valeur} (${x.code})` : x.valeur, offres: x.offres })) })}
    <p class="petit texte-2">${d.note} · ${nombre(d.offres_renseignees)} annonces · ${nombre(d.metiers_distincts)} métiers distincts.</p>`;
  return html`${bloc("Métiers de la fonction publique (nomenclature source)", source, false)}
    ${bloc("Codes ROME fournis par la source (natifs)", natif, true)}
    ${bloc("Codes ROME déduits (valeurs déduites)", deduit, true)}`;
}

function dessinerRome(c) {
  return html`<div class="grille-kpi">
      ${kpi({ libelle: "Annonces avec un code ROME", valeur: pourcentage(c.global.offres, c.offres), accent: true, mention: mentionSource({ source: "GET /api/couverture-rome", perimetre: `${nombre(c.global.offres)} sur ${nombre(c.offres)} · natif ou déduit`, limite: null }) })}
      ${kpi({ libelle: "Code natif (fourni par la source)", valeur: nombre(c.natif.offres), mention: mentionSource({ source: "La Bonne Alternance", perimetre: `${nombre(c.natif.codes_distincts)} codes distincts`, limite: null }) })}
      ${kpi({ libelle: "Code déduit (correspondance estimée)", valeur: nombre(c.deduit.offres), mention: mentionSource({ source: "table de correspondances validée", perimetre: `${nombre(c.deduit.codes_distincts)} codes distincts`, limite: null }) })}
      ${kpi({ libelle: "Fiches du référentiel ROME", valeur: nombre(c.referentiel.fiches), mention: mentionSource({ source: c.referentiel.version, perimetre: `${nombre(c.referentiel.fiches_avec_offres)} fiches reliées à au moins une annonce`, limite: null }) })}
    </div>
    <p class="petit texte-2">${nombre(c.sans_code)} annonces n'ont aucun code ROME. ${nombre(c.global.codes_distincts)} codes distincts au total (natifs et déduits). Code déduit : ${c.deduit.definition}. ${c.limites}</p>`;
}

const CHAMPS_QUALITE = [["region", "Région"], ["departement", "Département"], ["contrat", "Contrat"], ["date_publication", "Date de publication"], ["statut_connu", "Statut connu"], ["description", "Description"], ["lien_origine", "Lien d'origine"], ["competences", "Compétences détectées"], ["code_rome", "Code ROME"], ["salaire", "Salaire"]];

function dessinerQualite(q) {
  return html`<details class="donnees"><summary>Détail par source</summary><div class="tableau-boite" tabindex="0" role="region" aria-label="Tableau défilant"><table class="tableau">
    <caption>Part des annonces où le champ est renseigné, par source (${q.denominateur})</caption>
    <thead><tr><th scope="col">Champ</th>${q.sources.map((s) => html`<th scope="col" class="nombre">${SOURCES[s.source] ? SOURCES[s.source].nom : s.source}</th>`)}</tr></thead>
    <tbody>${CHAMPS_QUALITE.map(([cle, libelle]) => html`<tr><th scope="row">${libelle}</th>${q.sources.map((s) => html`<td class="nombre">${pourcentage(s.champs_renseignes[cle], s.offres)}</td>`)}</tr>`)}</tbody></table></div></details>
    <p class="petit texte-2">${q.limite}.</p>`;
}
