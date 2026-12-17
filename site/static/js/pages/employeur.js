// Écrans 05 (#/employeur) et 05 bis (#/employeur/candidatures) : MODE DÉMONSTRATION.
// Aucune donnée réelle de recrutement n'existe : chiffres, offres et profils ci-dessous sont FICTIFS, écrits dans
// ce fichier, étiquetés « Démo » à chaque bloc, et ne sont jamais envoyés ni lus depuis l'API.
// Aucun compte, aucune candidature, aucun profil réel ; le matching candidat → offres n'est pas une recherche de talents.
import { html, monter, nombre } from "../dom.js";
import { gabaritAppli } from "../layout.js";
import { message, badgeFonction, kpi, icone } from "../composants.js";

const DEMO = Object.freeze({
  kpi: [["Offres actives", "12", "sur 15 publiées"], ["Vues sur mes annonces", "2 486", "sur la période"], ["Candidatures reçues", "148", "toutes offres"],
    ["Taux de conversion", "6,0 %", "des vues en candidatures"], ["En cours de recrutement", "86", "présélection + entretien"]],
  entonnoir: [["Vues", 2486], ["Candidatures", 148], ["Présélection", 62], ["Entretiens", 24], ["Retenus", 8]],
  offres: [["Data Analyst", "Paris (75)", "Active", 842, 48], ["Chargé·e RH", "Créteil (94)", "Active", 623, 35], ["Chef·fe de projet", "Lyon (69)", "Active", 412, 27],
    ["Assistant·e administratif·ve", "Nanterre (92)", "Active", 340, 22], ["Technicien·ne support", "Lille (59)", "En pause", 269, 16]],
  candidatures: [["Candidat·e A (fictif)", "Data Analyst", "il y a 2 h", "À examiner"], ["Candidat·e B (fictif)", "Chargé·e RH", "il y a 5 h", "À examiner"], ["Candidat·e C (fictif)", "Chef·fe de projet", "hier", "Présélection"]],
});

const etiquetteDemo = html`<span class="badge badge-sans-point badge-demo">Démo · données fictives</span>`;

export async function afficher(ctx) {
  return ctx.chemin === "/employeur/candidatures" ? candidatures(ctx) : tableauDeBord(ctx);
}

function bandeau() {
  return html`<div class="bandeau-demo">${message({ type: "demo", titre: "Mode démonstration · vision cible", role: "note",
    texte: "Les chiffres de recrutement, offres et profils de cette page sont fictifs. Ils montrent l'espace employeur prévu, qui demandera des comptes et un nouveau socle technique. Aucun profil n'est réel.",
    actions: html`<a class="bouton bouton-secondaire" href="#/employeur/marche">Voir les données réelles du marché</a>` })}</div>`;
}

function tableauDeBord(ctx) {
  const max = DEMO.entonnoir[0][1];
  monter(ctx.app, gabaritAppli({ espace: "employeur", actif: "#/employeur", fil: [["Employeur", null], ["Tableau de bord"]] }, html`
    ${bandeau()}
    <header><span class="surtitre">Espace employeur · Mon recrutement</span><h1>Pilotez vos <span class="accent">recrutements</span>.</h1>
      <p class="intro">Vos offres, vos candidatures et leurs performances, au même endroit : maquette de démonstration.</p>
      <div class="ligne"><button type="button" class="bouton bouton-primaire" disabled>+ Publier une offre</button>${badgeFonction("bientot")}
        <a class="bouton bouton-secondaire" href="#/employeur/candidatures">Consulter les candidatures (démo)</a></div></header>
    <section aria-labelledby="t-kpi-demo"><h2 id="t-kpi-demo" class="visuellement-cache">Indicateurs de démonstration</h2>
      <div class="grille-kpi">${DEMO.kpi.map(([l, v, m], i) => kpi({ libelle: l, valeur: v, accent: i === 2, etiquette: etiquetteDemo, mention: html`<p class="mention-source">${m} · valeur fictive</p>` }))}</div></section>
    <div class="grille-2">
      <section class="carte" aria-labelledby="t-ent"><div class="carte-entete ligne-entre"><div><h2 id="t-ent">Entonnoir de recrutement</h2><p>Des vues aux candidats retenus</p></div>${etiquetteDemo}</div>
        <ol class="entonnoir">${DEMO.entonnoir.map(([l, v], i) => html`<li><span>${l}</span><span class="barre-piste" style="height:10px;background:var(--wr-neutre-fond);border-radius:5px;overflow:hidden"><span style="display:block;height:100%;width:${String(Math.max(2, (100 * v) / max).toFixed(1))}%;background:var(--wr-chart)"></span></span><span class="chiffre"><strong>${nombre(v)}</strong>${i ? html` <span class="petit texte-2">(${((100 * v) / DEMO.entonnoir[i - 1][1]).toFixed(1).replace(".", ",")} %)</span>` : ""}</span></li>`)}</ol></section>
      <section class="carte" aria-labelledby="t-perf"><div class="carte-entete ligne-entre"><div><h2 id="t-perf">Performance de mes offres</h2><p>Classées par nombre de vues</p></div>${etiquetteDemo}</div>
        <div class="tableau-boite" tabindex="0" role="region" aria-label="Tableau défilant"><table class="tableau"><caption class="visuellement-cache">Performance des offres (données fictives)</caption>
          <thead><tr><th scope="col">Offre</th><th scope="col">Statut</th><th scope="col" class="nombre">Vues</th><th scope="col" class="nombre">Candidatures</th></tr></thead>
          <tbody>${DEMO.offres.map(([t, l, s, v, c]) => html`<tr><th scope="row">${t}<br><span class="petit texte-2">${l}</span></th><td>${s}</td><td class="nombre">${nombre(v)}</td><td class="nombre">${nombre(c)}</td></tr>`)}</tbody></table></div></section>
      <section class="carte pile-s" aria-labelledby="t-dern"><div class="carte-entete ligne-entre"><div><h2 id="t-dern">Dernières candidatures</h2><p>Profils anonymisés et fictifs</p></div>${etiquetteDemo}</div>
        <ul class="pile-s" style="list-style:none;padding:0">${DEMO.candidatures.map(([n, o, q, s]) => html`<li class="ligne-entre"><span><strong>${n}</strong><br><span class="petit texte-2">${o} · ${q}</span></span><span class="badge badge-sans-point badge-bientot">${s}</span></li>`)}</ul>
        <a href="#/employeur/candidatures">Toutes les candidatures (démo) →</a></section>
      <section class="carte pile-s" aria-labelledby="t-talents"><div class="carte-entete ligne-entre"><div><h2 id="t-talents">Profils potentiellement compatibles</h2><p>Futur moteur de recherche de talents</p></div>${badgeFonction("bientot")}</div>
        ${message({ type: "info", titre: "Ce moteur reste à construire", texte: "Il est distinct du matching actuel, qui recommande des offres aux candidats à partir de leurs critères. Aucun profil candidat n'est collecté ni consultable." })}</section>
    </div>
    <a class="carte raccourci" href="#/employeur/marche"><span class="surtitre">Explorer · données réelles</span><h2>Comprendre votre marché.</h2>
      <p class="texte-2">Territoires, compétences et sources : l'observatoire calculé sur les annonces réellement collectées.</p><span class="ouvrir">Accéder aux données du marché ${icone("fleche", 16)}</span></a>`));
  return "Tableau de bord employeur (démo)";
}

function candidatures(ctx) {
  const etapes = [["Reçues", "Nouvelles candidatures à lire"], ["Présélection", "Profils retenus pour un échange"], ["Entretien", "Rendez-vous planifiés"], ["Retenues", "Décision positive"]];
  monter(ctx.app, gabaritAppli({ espace: "employeur", actif: "#/employeur/candidatures", fil: [["Employeur", "#/employeur"], ["Candidatures reçues"]] }, html`
    ${bandeau()}
    <header><span class="surtitre">Candidatures reçues</span><h1>Suivez chaque <span class="accent">recrutement</span>.</h1>
      <p class="intro">Le parcours recruteur prévu, étape par étape. Cette page n'est pas connectée : aucune candidature n'est reçue ni transmise.</p></header>
    <section class="carte pile" aria-labelledby="t-pipe"><div class="carte-entete ligne-entre"><div><h2 id="t-pipe">Pipeline de recrutement</h2><p>Vue prévue : une colonne par étape</p></div>${badgeFonction("bientot")}</div>
      <div class="colonnes-pipeline">${etapes.map(([e, d]) => html`<div class="colonne-pipeline"><strong>${e} · 0</strong><span class="petit texte-2">${d}</span><span class="petit texte-2">Carte candidat : exemple de mise en page</span></div>`)}</div></section>
    <div class="grille-2">
      <section class="carte pile-s" aria-labelledby="t-ok"><h2 id="t-ok">Ce qui fonctionne aujourd'hui</h2><p class="texte-2">Alimenté par les données réelles du corpus.</p>
        <ul class="pile-s" style="list-style:none;padding:0">
          <li><a href="#/employeur/marche">Comprendre le marché</a> : volumes, sources, territoires, compétences.</li>
          <li><a href="#/observatoire">Observatoire et carte</a> : lecture du marché par région et par source.</li>
          <li><a href="#/metiers">Fiches métiers ROME</a> : compétences, accès et mobilités d'un métier.</li></ul></section>
      <section class="carte pile-s" aria-labelledby="t-futur"><h2 id="t-futur">Ce qu'il faudra construire</h2><p class="texte-2">Nécessite un nouveau socle technique, non développé.</p>
        <ul class="pile-s" style="list-style:none;padding:0">
          <li class="ligne-entre"><span>Comptes et authentification</span>${badgeFonction("bientot")}</li>
          <li class="ligne-entre"><span>Publication d'offres</span>${badgeFonction("bientot")}</li>
          <li class="ligne-entre"><span>Réception des candidatures (consentement, stockage sécurisé, durée de conservation)</span>${badgeFonction("bientot")}</li>
          <li class="ligne-entre"><span>Messagerie et recherche de talents</span>${badgeFonction("bientot")}</li></ul></section>
    </div>
    <section class="carte pile-s" aria-labelledby="t-mes"><h2 id="t-mes">Mes offres d'emploi</h2>
      ${message({ type: "vide", titre: "Aucune offre", texte: "La publication d'offres n'est pas disponible dans cette version." })}</section>`));
  return "Candidatures reçues (démo)";
}
