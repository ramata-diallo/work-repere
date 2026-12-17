// Écran 01 — Accueil V6 (#/). Les chiffres viennent de GET /api/indicateurs et /api/referentiels ; s'ils sont
// indisponibles, un état d'erreur s'affiche à leur place (aucune valeur de secours écrite en dur).
// Photographies : banque d'images libre de droits (licence Unsplash, crédits dans static/photos/CREDITS.md), fichiers
// WebP locaux (démonstration hors connexion). Les personnes photographiées ne sont pas des utilisateurs (mention visible).
import { html, monter, nombre, pourcentage } from "../dom.js";
import { api } from "../api.js";
import { gabaritPublic } from "../layout.js";
import { messageErreurApi, squelette, icone } from "../composants.js";

const PHOTOS = "static/photos/";
const photo = (nom, alt, l, h, chargement = "lazy") => html`<img src="${PHOTOS}${nom}.webp" alt="${alt}" width="${l}" height="${h}" loading="${chargement}" decoding="async">`;

export async function afficher(ctx) {
  monter(ctx.app, gabaritPublic("#/", html`
    <section class="hero" aria-labelledby="t-hero"><div class="section">
      <div class="pile hero-texte">
        <span class="surtitre">Emploi · Orientation · Data</span>
        <h1 id="t-hero">Votre avenir professionnel <span class="accent">commence ici.</span></h1>
        <p class="intro">Trouvez les offres qui vous correspondent, valorisez vos compétences et explorez les opportunités du marché du travail.</p>
        <form class="recherche-hero" id="form-hero" role="search" aria-label="Rechercher une offre">
          <div class="champ"><label for="h-q" class="surtitre">Métier ou mot-clé</label><input id="h-q" name="q" maxlength="100" placeholder="Quel métier recherchez-vous ?" autocomplete="off"></div>
          <div class="champ etroit"><label for="h-region" class="surtitre">Où ?</label><select id="h-region" name="region"><option value="">Toute la France</option></select></div>
          <div class="champ etroit"><label for="h-source" class="surtitre">Type</label><select id="h-source" name="source"><option value="">Tous</option><option value="choisir_service_public">Emploi public</option><option value="la_bonne_alternance">Alternance</option><option value="region_idf">Région Île-de-France</option></select></div>
          <button type="submit" class="bouton bouton-primaire bouton-grand">Trouver mon emploi</button>
        </form>
        <p class="erreur" id="h-err" role="alert"></p>
        <p class="hero-liens"><a class="bouton bouton-secondaire" href="#/matching">Découvrir mon matching ${icone("fleche", 16)}</a>
          <span class="petit texte-2">Jusqu'à 5 offres expliquées, à partir de vos compétences ou de votre CV.</span></p>
      </div>
      <figure class="hero-photo">
        ${photo("hero-equipe-souriante", "Cinq collègues aux profils variés, souriants, réunis devant une baie vitrée", 1440, 900, "eager")}
        <div class="flottante actives" aria-hidden="true"><span class="pastille-active"></span> <strong id="hero-actives">…</strong> <span class="petit">annonces actives</span></div>
        <figcaption class="hero-carte"><span class="hero-carte-icone" aria-hidden="true">${icone("cible", 20)}</span>
          <span><strong>Vos compétences ont de la valeur.</strong><br><a href="#/metiers">Découvrez les métiers qui vous correspondent.</a></span></figcaption>
      </figure>
    </div></section>

    <section class="bandeau-chiffres sur-sombre" aria-label="Chiffres clés du corpus"><div class="section">
      <div id="zone-chiffres" class="chiffres-cles" aria-live="polite">${squelette("kpi", 4)}</div>
    </div></section>

    <section class="section pile" aria-labelledby="t-visages">
      <span class="surtitre">Des personnes, pas des profils</span>
      <h2 id="t-visages">Chaque recherche a un <span class="accent">visage</span>.</h2>
      <p class="texte-2">Photographies d'illustration (banque d'images libre de droits) : ces personnes ne sont pas des utilisatrices ou utilisateurs de WORKREPÈRE.</p>
      <div class="visages">
        ${[["visage-etudiante", "Jeune femme souriante travaillant sur un ordinateur portable, téléphone à l'oreille", "Étudiante en alternance", "Cherche un contrat près de chez elle et veut savoir ce qu'on attend d'elle.", "#/offres?source=la_bonne_alternance&statut=active", "Rechercher une alternance"],
           ["visage-reconversion", "Homme souriant travaillant sur un ordinateur portable", "En reconversion", "Compare ses compétences à celles d'un nouveau métier.", "#/matching", "Lancer mon matching"],
           ["visage-recruteuse", "Portrait d'une femme à lunettes souriante, en chemise blanche", "Recruteuse en PME", "Situe ses offres face au marché de sa région.", "#/employeur/marche", "Comprendre le marché"],
           ["visage-conseillere", "Deux femmes en entretien dans un bureau lumineux, l'une prend des notes", "Conseillère emploi", "Explique les métiers et leurs passerelles aux personnes qu'elle accompagne.", "#/metiers", "Explorer les métiers"]]
          .map(([i, alt, t, d, l, a]) => html`<article class="visage"><div class="portrait">${photo(i, alt, 600, 450)}</div><h3>${t}</h3><p class="texte-2">${d}</p><a href="${l}">${a} →</a></article>`)}
      </div>
    </section>

    <section class="section pile" aria-labelledby="t-services" id="services">
      <span class="surtitre">Nos services</span>
      <h2 id="t-services">Deux espaces. <span class="accent">Un socle commun.</span></h2>
      <div class="espaces">
        <a class="espace candidat" href="#/candidat"><span class="surtitre">Je suis candidat</span><h3>Trouvez un emploi.</h3><p>Cherchez, comparez, comprenez chaque offre.</p>
          <ul><li>Recherche filtrée par lieu, contrat, source</li><li>Mon matching : jusqu'à 5 offres expliquées</li><li>Fiches métiers ROME</li></ul><span class="bouton bouton-primaire">Espace candidat</span></a>
        <a class="espace employeur" href="#/employeur"><span class="surtitre" style="color:var(--wr-pastel)">Je suis employeur</span><h3>Lisez votre marché.</h3><p>Des indicateurs par territoire et par source.</p>
          <ul><li>Chiffres calculés sur le corpus réel</li><li>Observatoire et cartographie</li><li>Gestion des recrutements : évolution prévue (démo)</li></ul><span class="bouton bouton-primaire">Espace employeur</span></a>
      </div>
    </section>

    <section class="section pour-qui" aria-labelledby="t-qui">
      <div class="entretien">${photo("entretien", "Une jeune femme et un homme échangent autour d'une table dans un bureau moderne", 900, 600)}</div>
      <div class="pile">
        <span class="surtitre">Pour qui ?</span>
        <h2 id="t-qui">Pour celles et ceux qui <span class="accent">débutent</span>.</h2>
        <p class="intro">Étudiants, jeunes diplômés, personnes en reconversion : WORKREPÈRE explique ce que demande une offre avant que vous postuliez.</p>
        <ol class="etapes"><li><span class="num" aria-hidden="true">1</span><span><strong>Cherchez.</strong> Une offre par métier, lieu ou type.</span></li>
          <li><span class="num" aria-hidden="true">2</span><span><strong>Comparez.</strong> Vos compétences face à celles de l'annonce.</span></li>
          <li><span class="num" aria-hidden="true">3</span><span><strong>Comprenez.</strong> Le métier, ses accès, ses passerelles.</span></li></ol>
      </div>
    </section>

    <section class="bande-donnees sur-sombre" aria-labelledby="t-donnees" id="donnees"><div class="section pile">
      <div class="ligne-entre"><div><span class="surtitre" style="color:var(--wr-pastel)">Nos données</span><h2 id="t-donnees">Des chiffres. <span style="color:var(--wr-pastel)">Leurs limites.</span></h2></div>
        <a class="bouton bouton-primaire" href="#/observatoire">Voir l'observatoire</a></div>
      <div id="zone-donnees" aria-live="polite">${squelette("kpi", 4)}</div>
    </div></section>

    <section class="section pile" aria-labelledby="t-apropos" id="apropos">
      <span class="surtitre">Qui sommes-nous ?</span>
      <h2 id="t-apropos">Les données de l'emploi, <span class="accent">claires et utiles.</span></h2>
      <p class="intro">Né d'un projet de fin d'études en data engineering : des données ouvertes, contrôlées de bout en bout, au service des candidats.</p>
      <div class="valeurs">
        <div class="pile-s"><span class="num">01</span><h3>Accessibilité</h3><p class="texte-2">Lisible sans être expert des données.</p></div>
        <div class="pile-s"><span class="num">02</span><h3>Transparence</h3><p class="texte-2">Chaque chiffre affiche sa source et ses limites.</p></div>
        <div class="pile-s"><span class="num">03</span><h3>Explicabilité</h3><p class="texte-2">Un score justifié, compétence par compétence.</p></div>
      </div>
    </section>`));

  const form = document.getElementById("form-hero");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = form.elements.q.value.trim();
    const err = document.getElementById("h-err");
    if (q && q.length < 2) { err.textContent = "Saisissez au moins 2 caractères."; form.elements.q.setAttribute("aria-invalid", "true"); form.elements.q.focus(); return; }
    err.textContent = ""; form.elements.q.removeAttribute("aria-invalid");
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (form.elements.region.value) p.set("region", form.elements.region.value);
    if (form.elements.source.value) p.set("source", form.elements.source.value);
    p.set("statut", "active");
    window.location.hash = `#/offres?${p}`;
  });
  charger(ctx);
  return "Accueil";
}

async function charger(ctx) {
  const zone = document.getElementById("zone-donnees");
  let ind, ref;
  try { [ind, ref] = await Promise.all([api.indicateurs(), api.referentiels()]); } catch (e) {
    if (!ctx.actuelle()) return;
    monter(zone, messageErreurApi(e, { reessayer: "recharger-accueil" }));
    const chiffres = document.getElementById("zone-chiffres");
    if (chiffres) monter(chiffres, html`<p>Chiffres indisponibles : API WORKREPÈRE injoignable.</p>`);
    zone.addEventListener("click", (ev) => { if (ev.target.closest("[data-action='recharger-accueil']")) { monter(zone, squelette("kpi", 4)); charger(ctx); } }, { once: true });
    const h = document.getElementById("hero-actives"); if (h) h.textContent = "—";
    return;
  }
  if (!ctx.actuelle()) return;
  const chiffres = document.getElementById("zone-chiffres");
  if (chiffres) monter(chiffres, html`
    <div><strong>${nombre(ind.offres)}</strong><span>annonces dans le corpus (actives ou non)</span></div>
    <div><strong>${nombre(ind.statut_a_la_date_de_reference.active)}</strong><span>annonces actives à la date de référence de leur source</span></div>
    <div><strong>${nombre(ind.par_source.length)}</strong><span>sources publiques ouvertes</span></div>
    <div><strong>Top 5</strong><span>recommandations expliquées, critère par critère</span></div>`);
  const sel = document.getElementById("h-region");
  if (sel && sel.options.length === 1) ref.regions.forEach((r) => sel.add(new Option(r, r)));
  const st = ind.statut_a_la_date_de_reference;
  const h = document.getElementById("hero-actives"); if (h) h.textContent = nombre(st.active);
  const csp = (ind.par_source.find((s) => s.valeur === "choisir_service_public") || { offres: 0 }).offres;
  monter(zone, html`<div class="grille-kpi">
      <div class="kpi-public"><strong>${nombre(ind.offres)}</strong><span>annonces recensées, pas toutes en ligne</span></div>
      <div class="kpi-public"><strong>${nombre(st.active)}</strong><span>actives à la date propre à chaque source</span></div>
      <div class="kpi-public"><strong>${nombre(ind.par_source.length)}</strong><span>sources publiques</span></div>
      <div class="kpi-public"><strong>${nombre(ind.par_region.length)}</strong><span>régions représentées</span></div>
    </div>
    <p class="mention-source"><strong>${pourcentage(csp, ind.offres)} des annonces viennent du service public : ce n'est pas tout le marché.</strong> Un volume n'est pas une tension. Source : API WORKREPÈRE (GET /api/indicateurs).</p>
    <p><a href="#/methodologie" style="color:var(--wr-pastel)">Sources et méthodologie ${icone("fleche", 16)}</a></p>`);
}
