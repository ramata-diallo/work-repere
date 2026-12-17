// Pages publiques : Présentation (#/a-propos), Nos services (#/services), Nos données (#/donnees),
// Sources et méthodologie (#/methodologie). Les chiffres de « Nos données » viennent de l'API.
import { html, monter, nombre, pourcentage } from "../dom.js";
import { api } from "../api.js";
import { gabaritPublic } from "../layout.js";
import { kpi, barres, mentionSource, messageErreurApi, zoneChargement, badgeFonction, couleurSource } from "../composants.js";
import { SOURCES, STATUTS } from "../libelles.js";

const PAGES = {
  "a-propos": { titre: "Qui sommes-nous ?", rendu: aPropos },
  services: { titre: "Nos services", rendu: services },
  donnees: { titre: "Nos données", rendu: donnees },
  methodologie: { titre: "Sources et méthodologie", rendu: methodologie },
};

export async function afficher(ctx) {
  const page = PAGES[ctx.params[0]];
  monter(ctx.app, gabaritPublic(`#/${ctx.params[0]}`, html`<div class="section pile">${page.rendu()}</div>`));
  if (ctx.params[0] === "donnees") chargerDonnees(ctx);
  return page.titre;
}

function aPropos() {
  return html`<div class="prose">
    <span class="surtitre">Qui sommes-nous ?</span>
    <h1>Les données de l'emploi, <span class="accent">claires et utiles.</span></h1>
    <p class="intro">WORKREPÈRE est né d'un projet de fin d'études (Mastère Data Engineer) : des données ouvertes sur l'emploi, collectées, nettoyées et contrôlées de bout en bout, puis rendues lisibles pour les candidats.</p>
    <h2>Trois principes</h2>
    <ul><li><strong>Accessibilité</strong> : lisible sans être expert des données.</li>
      <li><strong>Transparence</strong> : chaque chiffre affiche sa source et ses limites.</li>
      <li><strong>Explicabilité</strong> : un score de matching justifié critère par critère, jamais présenté comme une probabilité d'embauche.</li></ul>
    <h2>Ce que WORKREPÈRE n'est pas</h2>
    <ul><li>Ce n'est pas un site de candidature : on postule sur le site d'origine de chaque annonce.</li>
      <li>Ce n'est pas une mesure complète du marché : le corpus vient surtout de la fonction publique.</li>
      <li>Aucun compte n'est nécessaire et aucune donnée personnelle n'est collectée.</li></ul>
    <p><a class="bouton bouton-primaire" href="#/methodologie">Sources et méthodologie</a></p></div>`;
}

function services() {
  const ligne = (t, d, l, etat) => html`<li class="carte pile-s"><div class="ligne-entre"><h3>${t}</h3>${etat ? badgeFonction(etat) : html`<span class="badge badge-active">Disponible</span>`}</div><p class="texte-2">${d}</p>${l ? html`<a href="${l}">Ouvrir →</a>` : ""}</li>`;
  return html`<span class="surtitre">Nos services</span>
    <h1>Deux espaces. <span class="accent">Un socle commun.</span></h1>
    <p class="intro">Ce qui fonctionne aujourd'hui sur les données réelles, et ce qui reste prévu.</p>
    <h2>Espace candidat</h2>
    <ul class="grille-3" style="list-style:none;padding:0">
      ${ligne("Recherche d'offres", "Filtres par lieu, contrat, source, statut, compétence et code ROME ; pagination côté serveur.", "#/offres?statut=active")}
      ${ligne("Fiche offre", "Texte de l'annonce, compétences détectées, rattachement au métier, lien vers l'annonce d'origine.", null)}
      ${ligne("Mon matching", "Jusqu'à 5 offres classées par compatibilité avec vos critères, avec l'explication du score.", "#/matching")}
      ${ligne("Métiers & compétences", "Fiches du référentiel ROME : définition, accès, compétences génériques, mobilités.", "#/metiers")}
      ${ligne("Observatoire", "Volumes par région et par source, qualité des champs, carte utilisable au clavier.", "#/observatoire")}
      ${ligne("Espace candidat de démonstration", "Profil fictif tiré de 4 CV, CV analysé par l'extraction V7, favoris et suivi de candidatures simulé, enregistrés sur l'appareil.", "#/candidat", "demo")}
    </ul>
    <h2>Espace employeur</h2>
    <ul class="grille-3" style="list-style:none;padding:0">
      ${ligne("Comprendre le marché", "Les indicateurs de l'observatoire, calculés sur les annonces réelles.", "#/employeur/marche")}
      ${ligne("Tableau de bord recruteur", "Maquette de démonstration, données fictives étiquetées.", "#/employeur", "demo")}
      ${ligne("Publication d'offres, candidatures, recherche de talents", "Nécessitent des comptes et un nouveau socle technique : non développés.", null, "bientot")}
    </ul>`;
}

function donnees() {
  return html`<span class="surtitre">Nos données</span>
    <h1>Des chiffres. <span class="accent">Leurs limites.</span></h1>
    <p class="intro">Les indicateurs ci-dessous sont lus en direct dans l'API WORKREPÈRE. Chacun indique sa source et son périmètre.</p>
    <div id="zone-pub-donnees">${zoneChargement("Chargement des indicateurs…", "kpi", 4)}</div>
    <p><a class="bouton bouton-secondaire" href="#/observatoire">Ouvrir l'observatoire</a> <a class="bouton bouton-discret" href="#/methodologie">Sources et méthodologie</a></p>`;
}

async function chargerDonnees(ctx) {
  const zone = document.getElementById("zone-pub-donnees");
  let ind;
  try { ind = await api.indicateurs(); } catch (e) { if (ctx.actuelle()) monter(zone, messageErreurApi(e)); return; }
  if (!ctx.actuelle()) return;
  const st = ind.statut_a_la_date_de_reference;
  monter(zone, html`<div class="pile"><div class="grille-kpi">
      ${kpi({ libelle: "Annonces recensées", valeur: nombre(ind.offres), mention: mentionSource({ source: `${ind.par_source.length} sources`, perimetre: "pas toutes en ligne", limite: null }) })}
      ${kpi({ libelle: "Actives à la date source", valeur: nombre(st.active), accent: true, mention: mentionSource({ source: "statut observé par source", perimetre: pourcentage(st.active, ind.offres), limite: null }) })}
      ${kpi({ libelle: "Régions représentées", valeur: nombre(ind.par_region.length), mention: mentionSource({ source: "annonces localisées", limite: null }) })}
      ${kpi({ libelle: "Avec compétence détectée", valeur: nombre(ind.offres_avec_competence), mention: mentionSource({ source: "dictionnaire WORKREPÈRE", perimetre: pourcentage(ind.offres_avec_competence, ind.offres), limite: null }) })}
    </div>
    <div class="grille-2">
      <section class="carte"><div class="carte-entete"><h2>Répartition par source</h2></div>${barres({ titreTableau: "Annonces par source", colonnes: ["Source", "Annonces", "Part"], items: ind.par_source.map((s) => ({ libelle: SOURCES[s.valeur] ? SOURCES[s.valeur].nom : s.valeur, offres: s.offres, couleur: couleurSource(s.valeur) })), denominateur: ind.offres })}</section>
      <section class="carte"><div class="carte-entete"><h2>Statut à la date de chaque source</h2></div>${barres({ titreTableau: "Annonces par statut", colonnes: ["Statut", "Annonces", "Part"], items: Object.entries(st).map(([k, v]) => ({ libelle: STATUTS[k] ? STATUTS[k].libelle : k, offres: v })), denominateur: ind.offres })}</section>
    </div>
    <section class="carte pile-s"><h2>Limites déclarées par l'API</h2><ul class="pile-s">${[].concat(ind.limites || []).map((l) => html`<li>${l}</li>`)}
      ${Object.entries(ind.denominateurs || {}).map(([k, v]) => html`<li><strong>${{ competences: "Compétences", contrat: "Contrat" }[k] || k}</strong> : ${v}</li>`)}</ul></section></div>`);
}

function methodologie() {
  return html`<div class="prose">
    <span class="surtitre">Sources et méthodologie</span>
    <h1>D'où viennent <span class="accent">les chiffres</span> ?</h1>
    <h2>Sources</h2>
    <ul><li><strong>Choisir le service public</strong> : offres d'emploi public (source majoritaire du corpus).</li>
      <li><strong>La Bonne Alternance</strong> : offres d'alternance, avec un code ROME fourni par la source.</li>
      <li><strong>Région Île-de-France</strong> : offres publiées par la Région.</li>
      <li><strong>Référentiel ROME v62 (France Travail)</strong> : fiches métiers, compétences génériques, mobilités.</li></ul>
    <h2>Définitions</h2>
    <ul><li><strong>Annonce recensée</strong> : toute annonce présente dans le corpus collecté, en ligne ou non.</li>
      <li><strong>Annonce active</strong> : active à la date de référence propre à chaque source, pas forcément aujourd'hui.</li>
      <li><strong>${STATUTS.expiree.libelle}</strong> : annonce sortie de sa période de validité à la date de référence (libellé provisoire).</li>
      <li><strong>Compétences détectées</strong> : repérées dans le texte des annonces par un dictionnaire ; distinctes des compétences génériques d'une fiche ROME.</li>
      <li><strong>ROME natif</strong> : code fourni par la source. <strong>ROME estimé</strong> : correspondance déduite par WORKREPÈRE à partir du métier indiqué, jamais une attribution du recruteur et pas toujours exacte.</li></ul>
    <h2>Le score de matching</h2>
    <p>Le moteur compare vos critères (métier, compétences, lieu, contrat) aux informations de chaque annonce. La <strong>compatibilité</strong> est la moyenne pondérée des critères évaluables ; la <strong>couverture</strong> indique la part des critères demandés qui ont pu être évalués. Le classement utilise un score ajusté qui tient compte des deux. C'est une compatibilité avec vos critères, <strong>pas une probabilité d'être recruté·e</strong>.</p>
    <h2>Limites</h2>
    <ul><li>Corpus non représentatif du marché national : surtout de l'emploi public.</li>
      <li>Un volume d'annonces n'est pas une mesure de tension.</li>
      <li>Champs incomplets : contrat souvent absent, aucun salaire dans les sources.</li>
      <li>Le rattachement ROME ne concerne qu'une petite partie des annonces (taux natif, déduit et global dans l'observatoire) ; les codes déduits sont estimés, pas attribués par le recruteur.</li>
      <li>Carte : contours administratifs officiels des régions ; les annonces sans région, dont celles des collectivités d'outre-mer, n'y figurent pas.</li></ul>
    <h2>Accessibilité</h2>
    <p>Le site vise les critères du RGAA et des WCAG 2.2 niveau AA (navigation au clavier, focus visible, alternatives textuelles aux graphiques et à la carte). Aucune conformité complète n'est déclarée : l'audit reste à finaliser.</p></div>`;
}
