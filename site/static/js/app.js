// WORKREPÈRE — routeur par fragment (#/…). Le site est servi en fichiers statiques : le routage par fragment évite
// toute réécriture d'URL côté serveur. Chaque page gère son gabarit et ses appels à l'API.
import { annoncer } from "./dom.js";

const ROUTES = [
  [/^\/$/, "accueil"],
  [/^\/(a-propos|services|donnees|methodologie)$/, "public"],
  [/^\/candidat$/, "candidat"],
  [/^\/candidat\/(profil|cv|favoris|candidatures|aide)$/, "espace"],
  [/^\/offres$/, "recherche"],
  [/^\/offres\/(.+)$/, "offre"],
  [/^\/matching$/, "matching"],
  [/^\/metiers$/, "metiers"],
  [/^\/metiers\/([A-Za-z0-9]+)$/, "metier"],
  [/^\/observatoire$/, "observatoire"],
  [/^\/employeur$/, "employeur"],
  [/^\/employeur\/candidatures$/, "employeur"],
  [/^\/employeur\/marche$/, "observatoire"],
];

let generation = 0;
const app = document.getElementById("app");

function lireFragment() {
  const brut = window.location.hash.replace(/^#/, "") || "/";
  const [chemin, requete = ""] = brut.split("?");
  return { chemin: chemin || "/", query: new URLSearchParams(requete) };
}

async function naviguer() {
  const ma = ++generation;
  const { chemin, query } = lireFragment();
  let module = "introuvable", params = [];
  for (const [motif, nom] of ROUTES) {
    const m = chemin.match(motif);
    if (m) { module = nom; params = m.slice(1).map((p) => { try { return decodeURIComponent(p); } catch { return p; } }); break; }
  }
  const ctx = {
    chemin, query, params, app,
    actuelle: () => ma === generation,          // une réponse arrivée après une autre navigation est ignorée
  };
  try {
    const page = await import(`./pages/${module}.js`);
    if (!ctx.actuelle()) return;
    const titre = await page.afficher(ctx);
    if (!ctx.actuelle()) return;
    document.title = titre ? `${titre} · WORKREPÈRE` : "WORKREPÈRE";
    window.scrollTo(0, 0);
    const h1 = app.querySelector("h1");
    if (h1 && naviguer.dejaRendu) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
    if (naviguer.dejaRendu) annoncer(`Page chargée : ${titre || "WORKREPÈRE"}`);
    naviguer.dejaRendu = true;
  } catch (e) {
    console.error(e);
    app.innerHTML = '<main id="contenu" class="contenu"><h1>Erreur d\'affichage</h1><p>La page n\'a pas pu être affichée. Rechargez la page.</p></main>';
  }
}

// Comportements globaux : menus « Plus » et menu public mobile, fermeture par Échap.
document.addEventListener("click", (e) => {
  const bouton = e.target.closest("[data-action='menu-plus'], [data-action='menu-public']");
  if (bouton) {
    const cible = document.getElementById(bouton.getAttribute("aria-controls"));
    const ouvert = bouton.getAttribute("aria-expanded") === "true";
    bouton.setAttribute("aria-expanded", String(!ouvert));
    if (bouton.dataset.action === "menu-plus") cible.hidden = ouvert; else cible.classList.toggle("ouvert", !ouvert);
    return;
  }
  const plus = document.querySelector("[data-action='menu-plus'][aria-expanded='true']");
  if (plus && !e.target.closest(".menu-plus")) { plus.setAttribute("aria-expanded", "false"); document.getElementById("panneau-plus").hidden = true; }
});
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  const plus = document.querySelector("[data-action='menu-plus'][aria-expanded='true']");
  if (plus) { plus.setAttribute("aria-expanded", "false"); document.getElementById("panneau-plus").hidden = true; plus.focus(); }
  const pub = document.querySelector("[data-action='menu-public'][aria-expanded='true']");
  if (pub) { pub.setAttribute("aria-expanded", "false"); document.getElementById("nav-publique").classList.remove("ouvert"); pub.focus(); }
});

// Lien d'évitement : le fragment sert au routage, on déplace donc le focus sans changer l'adresse.
document.getElementById("evitement").addEventListener("click", (e) => {
  e.preventDefault();
  const main = document.getElementById("contenu");
  if (main) { main.focus(); main.scrollIntoView(); }
});

window.addEventListener("hashchange", naviguer);
naviguer();
