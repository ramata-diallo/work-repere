// Écran 02 — Tableau de bord candidat (#/candidat) : synthèse du profil de démonstration actif (demo.js : profil,
// compétences, favoris, candidatures simulées, dernières recommandations), puis indicateurs du marché servis par
// GET /api/indicateurs et /api/referentiels. Les recommandations affichées sont celles renvoyées par l'API au dernier
// calcul (jamais recalculées ici).
import { html, monter, nombre, pourcentage, dateCourte } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { kpi, barres, zoneChargement, messageErreurApi, mentionSource, icone, message } from "../composants.js";
import { profil, assurerCompetences, STATUTS_CANDIDATURE, initiales, nomAffiche } from "../demo.js";

export async function afficher(ctx) {
  const p = profil();
  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: "#/candidat", fil: [["Candidat", null], ["Tableau de bord"]] }, html`
    <header><span class="surtitre">Votre espace candidat</span><h1>Bonjour ${p.prenom || ""}. <span class="accent">On avance ?</span></h1>
      <p class="intro">Votre profil, vos compétences, vos offres et vos candidatures, au même endroit. Profil de démonstration : rien n'est envoyé à un serveur.</p></header>
    <section class="carte carte-profil" aria-labelledby="t-moi">
      <span class="avatar avatar-grand" aria-hidden="true">${initiales(p)}</span>
      <div class="pile-s"><h2 id="t-moi" class="profil-nom">${nomAffiche(p)}</h2><span class="texte-2">${[p.titre, p.ville || p.region].filter(Boolean).join(" · ")}</span>
        <span class="ligne"><span class="badge badge-sans-point badge-demo">Profil de démonstration</span><span class="petit texte-2">${p.fichier}</span></span></div>
      <div class="ligne"><a class="bouton bouton-secondaire" href="#/candidat/profil">Mon profil</a><a class="bouton bouton-discret" href="#/candidat/profil">Changer de profil</a></div>
    </section>
    <div class="grille-2 tableau-bord">
      <section class="carte pile-s" aria-labelledby="t-comp-tb"><div class="ligne-entre"><h2 id="t-comp-tb">Mes compétences</h2><span class="compteur-titre" id="tb-nb-comp">${p.competences.length}</span></div>
        <div id="tb-comp">${competences(p)}</div>
        <p><a href="#/matching">Ajuster dans Mon matching →</a></p></section>
      <section class="carte pile-s" aria-labelledby="t-reco-tb"><div class="ligne-entre"><h2 id="t-reco-tb">Mes recommandations</h2>${p.recommandations ? html`<span class="compteur-titre">${p.recommandations.items.length}</span>` : ""}</div>
        ${recommandations(p)}</section>
      <section class="carte pile-s" aria-labelledby="t-fav-tb"><div class="ligne-entre"><h2 id="t-fav-tb">Mes favoris</h2><span class="compteur-titre">${p.favoris.length}</span></div>
        ${p.favoris.length ? html`<ul class="liste-courte">${p.favoris.slice(0, 3).map((f) => html`<li><a href="#/offres/${encodeURIComponent(f.id_offre)}">${f.titre}</a><span class="petit texte-2">${[f.entreprise, f.lieu].filter(Boolean).join(" · ")}</span></li>`)}</ul>
          <p><a href="#/candidat/favoris">${p.favoris.length > 1 ? `Voir mes ${p.favoris.length} favoris` : "Voir mon favori"} →</a></p>`
          : html`<p class="texte-2">Aucune offre enregistrée. Utilisez le cœur dans la recherche, une fiche offre ou vos recommandations.</p>`}</section>
      <section class="carte pile-s" aria-labelledby="t-cand-tb"><div class="ligne-entre"><h2 id="t-cand-tb">Mes candidatures</h2><span class="compteur-titre">${p.candidatures.length}</span></div>
        ${p.candidatures.length ? html`<ul class="statuts-suivi">${Object.entries(STATUTS_CANDIDATURE).map(([k, lib]) => html`<li><span class="badge badge-sans-point statut-suivi statut-${k}">${lib}</span><strong>${p.candidatures.filter((c) => c.statut_suivi === k).length}</strong></li>`)}</ul>
          <p><a href="#/candidat/candidatures">Suivre mes candidatures →</a></p>`
          : html`<p class="texte-2">Aucun suivi. Depuis une fiche offre, choisissez « Suivre ma candidature » (simulation : rien n'est transmis).</p>`}</section>
    </div>
    <section aria-labelledby="t-commencer" class="pile"><h2 id="t-commencer">Accès rapides</h2>
      <div class="raccourcis">
        <a class="carte raccourci" href="#/matching?lancer=1">${icone("cible", 24)}<h3>Lancer mes recommandations</h3><p class="texte-2">Jusqu'à 5 offres classées à partir de votre profil.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
        <a class="carte raccourci" href="#/candidat/cv">${icone("document", 24)}<h3>Mon CV</h3><p class="texte-2">Le consulter et l'analyser avec l'extraction V7.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
        <a class="carte raccourci" href="#/offres?statut=active">${icone("recherche", 24)}<h3>Rechercher un emploi</h3><p class="texte-2">Lieu, type, source, compétence.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
        <a class="carte raccourci" href="#/metiers">${icone("metier", 24)}<h3>Explorer les métiers</h3><p class="texte-2">Définition, compétences, accès, mobilités.</p><span class="ouvrir">Ouvrir ${icone("fleche", 16)}</span></a>
      </div></section>
    <section aria-labelledby="t-chiffres" class="pile"><h2 id="t-chiffres">Le marché en chiffres</h2><div id="kpi">${zoneChargement("Chargement des indicateurs…", "kpi", 4)}</div></section>
    <div class="grille-2" id="analyses">${zoneChargement("Chargement…", "cartes", 2)}</div>`));
  charger(ctx);
  completer(ctx, p);
  document.getElementById("contenu").addEventListener("click", (e) => { if (e.target.closest("[data-action='recharger']")) charger(ctx); });
  return "Tableau de bord candidat";
}

function competences(p) {
  if (!p.competences_source) return html`<p class="petit texte-2" id="tb-comp-etat">Analyse du CV fictif par l'extraction V7…</p>`;
  if (!p.competences.length) return html`<p class="texte-2">Aucune compétence dans le profil.</p>`;
  const visibles = p.competences.slice(0, 10);
  return html`<ul class="puces">${visibles.map(([, lib]) => html`<li class="puce puce-acquise">${lib}</li>`)}${p.competences.length > 10 ? html`<li class="puce">+ ${p.competences.length - 10}</li>` : ""}</ul>
    <p class="petit texte-2">${p.competences_source === "cv" ? "Extraites de votre CV par l'extraction V7." : "Modifiées par vous."}</p>`;
}

function recommandations(p) {
  const r = p.recommandations;
  if (!r) return html`<p class="texte-2">Pas encore calculées pour ce profil.</p><div class="ligne"><a class="bouton bouton-primaire" href="#/matching?lancer=1">Lancer mes recommandations ${icone("fleche", 16)}</a></div>`;
  if (!r.items.length) return html`<p class="texte-2">Aucune correspondance suffisante au dernier calcul (${dateCourte(r.date)}).</p><p><a href="#/matching">Ajuster mes critères →</a></p>`;
  return html`<ol class="liste-courte">${r.items.map((x) => html`<li><a href="#/offres/${encodeURIComponent(x.id_offre)}">${x.titre}</a><span class="petit texte-2">${[x.entreprise, x.lieu].filter(Boolean).join(" · ")}</span><strong class="score-court">${String(x.score).replace(".", ",")}<span class="petit texte-2">/100</span></strong></li>`)}</ol>
    <p class="petit texte-2">${r.moteur} · calcul du ${dateCourte(r.date)} · ${nombre(r.offres_examinees)} annonces examinées.</p>
    <p><a href="#/matching?lancer=1">Recalculer →</a></p>`;
}

async function completer(ctx, p) {
  if (p.competences_source) return;
  try { await assurerCompetences(p.code); } catch (e) {
    const z = document.getElementById("tb-comp-etat");
    if (z && ctx.actuelle()) z.textContent = `CV non analysé (${e.message}). Les compétences peuvent être choisies dans Mon matching.`;
    return;
  }
  if (!ctx.actuelle()) return;
  const q = profil();
  monter(document.getElementById("tb-comp"), competences(q));
  document.getElementById("tb-nb-comp").textContent = String(q.competences.length);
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
  </div>${mentionSource({ source: "GET /api/indicateurs", limite: ind.limites })}
  ${message({ type: "info", titre: "Recensées ou actives ?", texte: "Une annonce recensée figure dans le corpus collecté ; une annonce active l'était à la date de référence de sa source. Dans les deux cas, sa disponibilité est à confirmer sur le site du recruteur." })}`);
  monter(document.getElementById("analyses"), html`
    <section class="carte" aria-labelledby="t-comp"><div class="carte-entete"><h2 id="t-comp">Compétences les plus demandées</h2>
      <p>Sur ${nombre(ind.offres_avec_competence)} annonces avec au moins une compétence détectée</p></div>
      ${barres({ titreTableau: "Compétences détectées dans les annonces", colonnes: ["Compétence", "Annonces", "Part"], items: ind.competences.slice(0, 6), denominateur: ind.offres_avec_competence, libelleDenominateur: "part des annonces avec compétence" })}
      <p><a href="#/metiers">Voir les métiers et leurs compétences ROME →</a></p></section>
    <section class="carte" aria-labelledby="t-ou"><div class="carte-entete"><h2 id="t-ou">Où chercher ?</h2><p>Régions avec le plus d'annonces recensées</p></div>
      ${barres({ titreTableau: "Annonces par région", colonnes: ["Région", "Annonces"], items: ind.par_region.slice(0, 6), couleur: "barres-petrole" })}
      <p><a href="#/observatoire">Ouvrir la carte →</a></p></section>`);
}
