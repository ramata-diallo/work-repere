// Écran 02 — Tableau de bord candidat (#/candidat). Indicateurs servis par GET /api/indicateurs et /api/referentiels.
import { html, monter, nombre, pourcentage } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { kpi, barres, zoneChargement, messageErreurApi, mentionSource, icone, badgeFonction, message } from "../composants.js";

export async function afficher(ctx) {
  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: "#/candidat", fil: [["Candidat", null], ["Tableau de bord"]] }, html`
    <header><span class="surtitre">Votre espace candidat</span><h1>Trouvez. Comparez. <span class="accent">Avancez.</span></h1>
      <p class="intro">Accès libre, sans compte. Rien n'est enregistré sur un serveur.</p></header>
    <section aria-labelledby="t-chiffres"><h2 id="t-chiffres" class="visuellement-cache">Chiffres clés</h2><div id="kpi">${zoneChargement("Chargement des indicateurs…", "kpi", 4)}</div></section>
    <section aria-labelledby="t-commencer" class="pile"><h2 id="t-commencer">Par où commencer ?</h2>
      <div class="raccourcis">
        <a class="carte raccourci" href="#/matching">${icone("cible", 24)}<h3>Mon matching</h3><p class="texte-2">Jusqu'à 5 offres classées. Ce que vous avez, ce qui manque.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
        <a class="carte raccourci" href="#/offres?statut=active">${icone("recherche", 24)}<h3>Rechercher un emploi</h3><p class="texte-2">Lieu, type, source, compétence.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
        <a class="carte raccourci" href="#/metiers">${icone("metier", 24)}<h3>Explorer les métiers</h3><p class="texte-2">Définition, compétences, accès, mobilités.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
      </div></section>
    <div class="grille-2" id="analyses">${zoneChargement("Chargement…", "cartes", 2)}</div>
    <div class="grille-2">
      <section class="carte pile-s" aria-labelledby="t-fav"><div class="ligne-entre"><h2 id="t-fav">Mes favoris</h2>${badgeFonction("bientot")}</div><p class="texte-2">Enregistrer des offres et des métiers sur cet appareil : fonction prévue, non disponible.</p></section>
      <section class="carte pile-s" aria-labelledby="t-cand"><div class="ligne-entre"><h2 id="t-cand">Mes candidatures</h2>${badgeFonction("bientot")}</div><p class="texte-2">Suivi personnel à venir. Aujourd'hui, on postule sur le site d'origine de l'annonce.</p></section>
    </div>`));
  charger(ctx);
  document.getElementById("contenu").addEventListener("click", (e) => { if (e.target.closest("[data-action='recharger']")) charger(ctx); });
  return "Tableau de bord candidat";
}

async function charger(ctx) {
  let ind, ref;
  try { [ind, ref] = await Promise.all([api.indicateurs(), api.referentiels()]); } catch (e) {
    if (!ctx.actuelle()) return;
    monter(document.getElementById("kpi"), messageErreurApi(e, { reessayer: "recharger" }));
    monter(document.getElementById("analyses"), "");
    return;
  }
  if (!ctx.actuelle()) return;
  const st = ind.statut_a_la_date_de_reference;
  monter(document.getElementById("kpi"), html`<div class="grille-kpi">
    ${kpi({ libelle: "Annonces recensées", valeur: nombre(ind.offres), mention: mentionSource({ source: `${ind.par_source.length} sources`, perimetre: "corpus historique, pas toutes en ligne", limite: null }) })}
    ${kpi({ libelle: "Actives à la date source", valeur: nombre(st.active), accent: true, mention: mentionSource({ source: "statut observé par source", perimetre: pourcentage(st.active, ind.offres) + " des annonces", limite: null }) })}
    ${kpi({ libelle: "Codes ROME natifs présents", valeur: nombre(ref.metiers_rome.length), mention: mentionSource({ source: "codes fournis par La Bonne Alternance", perimetre: "fiches métiers distinctes", limite: null }) })}
    ${kpi({ libelle: "Avec compétences détectées", valeur: nombre(ind.offres_avec_competence), mention: mentionSource({ source: "dictionnaire WORKREPÈRE", perimetre: pourcentage(ind.offres_avec_competence, ind.offres) + " du corpus", limite: null }) })}
  </div>${mentionSource({ source: "GET /api/indicateurs", limite: ind.limites })}`);
  monter(document.getElementById("analyses"), html`
    <section class="carte" aria-labelledby="t-comp"><div class="carte-entete"><h2 id="t-comp">Compétences les plus demandées</h2>
      <p>Sur ${nombre(ind.offres_avec_competence)} annonces avec au moins une compétence détectée</p></div>
      ${barres({ titreTableau: "Compétences détectées dans les annonces", colonnes: ["Compétence", "Annonces", "Part"], items: ind.competences.slice(0, 6), denominateur: ind.offres_avec_competence, libelleDenominateur: "part des annonces avec compétence" })}
      <p><a href="#/metiers">Voir les métiers et leurs compétences ROME →</a></p></section>
    <section class="carte" aria-labelledby="t-ou"><div class="carte-entete"><h2 id="t-ou">Où chercher ?</h2><p>Régions avec le plus d'annonces recensées</p></div>
      ${barres({ titreTableau: "Annonces par région", colonnes: ["Région", "Annonces"], items: ind.par_region.slice(0, 6), couleur: "barres-petrole" })}
      <p><a href="#/observatoire">Ouvrir la carte →</a></p></section>`);
}
