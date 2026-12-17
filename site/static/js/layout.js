// WORKREPÈRE — gabarits (lot 3) : site public, barre latérale candidat/explorer et employeur, en-tête, onglets mobiles.
import { html } from "./dom.js";
import { icone, badgeFonction } from "./composants.js";
import { profil, compteurs, initiales, nomAffiche } from "./demo.js";

const NAV_PUBLIQUE = [
  ["#/", "Accueil"], ["#/offres?statut=active", "Offres d'emploi"], ["#/metiers", "Explorer"],
  ["#/a-propos", "Qui sommes-nous ?"], ["#/services", "Nos services"], ["#/donnees", "Nos données"], ["#/methodologie", "Sources et méthodologie"],
];

export function gabaritPublic(actif, contenu) {
  return html`
  <div class="public">
    <header class="entete-public"><div class="interieur">
      <a class="logo" href="#/" aria-label="WORKREPÈRE, accueil">workrepère<span aria-hidden="true">.</span></a>
      <button type="button" class="bouton bouton-secondaire menu-public-bouton" aria-expanded="false" aria-controls="nav-publique" data-action="menu-public">Menu</button>
      <nav id="nav-publique" class="nav-public" aria-label="Navigation principale">
        ${NAV_PUBLIQUE.map(([href, libelle]) => html`<a href="${href}" ${href === actif ? html`aria-current="page"` : ""}>${libelle}</a>`)}
      </nav>
      <div class="actions"><a class="bouton bouton-secondaire" href="#/candidat">Espace candidat</a><a class="bouton bouton-sombre" href="#/employeur">Espace employeur</a></div>
    </div></header>
    <main id="contenu" tabindex="-1">${contenu}</main>
    ${piedDePage()}
  </div>`;
}

function piedDePage() {
  return html`<footer class="pied sur-sombre">
    <div class="interieur">
      <div class="pile-s"><a class="logo" href="#/">workrepère<span aria-hidden="true">.</span></a><p>L'emploi, autrement.</p></div>
      <nav aria-labelledby="pied-apropos"><h2 id="pied-apropos">À propos</h2><ul><li><a href="#/a-propos">Qui sommes-nous ?</a></li><li><a href="#/services">Nos services</a></li></ul></nav>
      <nav aria-labelledby="pied-ressources"><h2 id="pied-ressources">Ressources</h2><ul><li><a href="#/metiers">Explorer les métiers</a></li><li><a href="#/donnees">Nos données</a></li><li><a href="#/methodologie">Sources et méthodologie</a></li></ul></nav>
      <div><h2>Aide</h2><ul><li>Contact : à renseigner</li><li>Mentions légales : à rédiger</li><li>Confidentialité : à rédiger</li></ul></div>
    </div>
    <p class="mention">Sources : Choisir le service public, La Bonne Alternance, Région Île-de-France, référentiel ROME (France Travail). Projet de fin d'études · Mastère Data Engineer.</p>
  </footer>`;
}

// Menus des espaces : [type, href|null, libellé long, libellé court, icône]
const MENU_CANDIDAT = [
  ["rubrique", "Candidat"],
  ["lien", "#/candidat", "Tableau de bord", "Accueil", "accueil"],
  ["lien", "#/offres?statut=active", "Rechercher un emploi", "Offres", "recherche"],
  ["lien", "#/matching", "Mon matching", "Matching", "cible"],
  ["lien", "#/candidat/favoris", "Mes favoris", "Favoris", "coeur", null, "favoris"],
  ["lien", "#/candidat/candidatures", "Mes candidatures", "Suivi", "dossier", null, "candidatures"],
  ["rubrique", "Explorer"],
  ["lien", "#/metiers", "Métiers & compétences", "Métiers", "metier"],
  ["lien", "#/observatoire", "Observatoire", "Marché", "carte"],
  ["rubrique", "Mon espace"],
  ["lien", "#/candidat/profil", "Mon profil", "Profil", "personne"],
  ["lien", "#/candidat/cv", "Mon CV", "CV", "document"],
  ["lien", "#/candidat/aide", "Paramètres et aide", "Aide", "reglages"],
];
const MENU_EMPLOYEUR = [
  ["rubrique", "Mon recrutement"],
  ["lien", "#/employeur", "Tableau de bord", "Accueil", "accueil", "demo"],
  ["bientot", null, "Mes offres", "Offres", "dossier"],
  ["lien", "#/employeur/candidatures", "Candidatures reçues", "Candid.", "personne", "demo"],
  ["bientot", null, "Matching & talents", "Talents", "cible"],
  ["rubrique", "Explorer"],
  ["lien", "#/employeur/marche", "Comprendre le marché", "Marché", "carte"],
  ["lien", "#/metiers", "Métiers & compétences", "Métiers", "metier"],
  ["rubrique", "Mon organisation"],
  ["bientot", null, "Profil entreprise", "Profil", "personne"],
  ["bientot", null, "Paramètres", "Réglages", "reglages"],
];
const ONGLETS_MOBILES = [
  ["#/", "Accueil", "accueil"], ["#/offres?statut=active", "Rechercher", "recherche"],
  ["#/matching", "Matching", "cible"], ["#/metiers", "Explorer", "explorer"],
];

const memeRoute = (href, actif) => href.split("?")[0] === actif;

/**
 * Gabarit des espaces applicatifs.
 * @param {object} o espace ("candidat" | "employeur"), actif (route sans requête), fil (liste [libellé, href|null])
 */
export function gabaritAppli({ espace = "candidat", actif, fil = [], actionsEntete = null }, contenu) {
  // Les fonctions non disponibles ne figurent pas dans la navigation (elles restent signalées dans les pages qui les
  // évoquent) ; une rubrique sans lien disponible disparaît avec elles.
  const complet = (espace === "employeur" ? MENU_EMPLOYEUR : MENU_CANDIDAT).filter((m) => m[0] !== "bientot");
  const menu = complet.filter((m, i) => m[0] !== "rubrique" || (complet[i + 1] && complet[i + 1][0] === "lien"));
  const libelleMenu = espace === "employeur" ? "Menu de l'espace employeur" : "Menu de l'espace candidat";
  const n = espace === "candidat" ? compteurs() : {};
  const compteur = (cle) => (cle ? html`<span class="compteur-menu" data-compteur="${cle}" ${n[cle] ? "" : html`hidden`}>${n[cle] || ""}</span>` : "");
  const p = espace === "candidat" ? profil() : null;
  const profilEntete = p ? html`<a class="profil-entete" href="#/candidat/profil" title="Profil de démonstration : changer ou modifier"><span class="avatar" aria-hidden="true">${initiales(p)}</span><span class="profil-entete-texte"><strong>${nomAffiche(p)}</strong><span>Profil de démonstration</span></span></a>` : "";
  const autre = espace === "employeur" ? html`<a class="bouton bouton-secondaire" href="#/candidat">Espace candidat</a>` : html`<a class="bouton bouton-secondaire" href="#/employeur">Espace employeur</a>`;
  return html`
  <div class="appli">
    <aside class="menu-lateral sur-sombre" aria-label="${libelleMenu}">
      <a class="logo" href="#/" aria-label="WORKREPÈRE, accueil"><span class="logo-long">workrepère</span><span class="libelle-court" aria-hidden="true">wr</span><span aria-hidden="true">.</span></a>
      <nav aria-label="${libelleMenu}">
        ${menu.map((m) => {
          if (m[0] === "rubrique") return html`<span class="rubrique">${m[1]}</span>`;
          if (m[0] === "bientot") return html`<span class="bientot" aria-disabled="true">${icone(m[4])}<span class="libelle-long">${m[2]}</span><span class="libelle-court">${m[3]}</span><span class="visuellement-cache"> : bientôt disponible</span>${badgeFonction("bientot")}</span>`;
          return html`<a href="${m[1]}" ${memeRoute(m[1], actif) ? html`aria-current="page"` : ""}>${icone(m[4])}<span class="libelle-long">${m[2]}</span><span class="libelle-court">${m[3]}</span>${m[5] === "demo" ? html`<span class="visuellement-cache"> (démonstration)</span>` : ""}${compteur(m[6])}</a>`;
        })}
      </nav>
    </aside>
    <div class="zone">
      <header class="entete-appli">
        <a class="logo logo-mobile" href="#/" aria-label="WORKREPÈRE, accueil">workrepère<span aria-hidden="true">.</span></a>
        <nav class="fil" aria-label="Fil d'Ariane"><ol>
          <li><a href="#/">WORKREPÈRE</a></li>
          ${fil.map(([libelle, href], i) => i === fil.length - 1 ? html`<li><span aria-current="page">${libelle}</span></li>` : html`<li>${href ? html`<a href="${href}">${libelle}</a>` : libelle}</li>`)}
        </ol></nav>
        <div class="actions">${actionsEntete || ""}${profilEntete}${autre}
          <div class="menu-plus">
            <button type="button" class="bouton bouton-secondaire" aria-expanded="false" aria-controls="panneau-plus" data-action="menu-plus">${icone("plus")}<span>Plus</span></button>
            <div class="panneau" id="panneau-plus" hidden>
              ${menu.filter((m) => m[0] === "lien").map((m) => html`<a href="${m[1]}" ${memeRoute(m[1], actif) ? html`aria-current="page"` : ""}>${m[2]}</a>`)}
              ${espace === "employeur" ? html`<a href="#/candidat">Espace candidat</a>` : html`<a href="#/employeur">Espace employeur</a>`}
              <a href="#/methodologie">Sources et méthodologie</a>
            </div>
          </div>
        </div>
      </header>
      <main id="contenu" class="contenu" tabindex="-1">${contenu}</main>
    </div>
    <nav class="onglets-mobile sur-sombre" aria-label="Navigation mobile">
      ${ONGLETS_MOBILES.map(([href, libelle, ic]) => html`<a href="${href}" ${memeRoute(href, actif) || (href === "#/" && actif === "#/candidat") ? html`aria-current="page"` : ""}>${icone(ic, 20)}<span>${libelle}</span></a>`)}
    </nav>
  </div>`;
}
