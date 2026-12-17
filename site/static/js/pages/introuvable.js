// Route inconnue : message clair et liens de sortie.
import { html, monter } from "../dom.js";
import { gabaritPublic } from "../layout.js";
import { message } from "../composants.js";

export async function afficher(ctx) {
  monter(ctx.app, gabaritPublic(null, html`<div class="section pile"><h1>Page introuvable</h1>
    ${message({ type: "vide", titre: "Cette adresse ne correspond à aucune page", texte: "Le lien est peut-être incomplet. Revenez à l'accueil ou lancez une recherche.",
      actions: html`<a class="bouton bouton-primaire" href="#/">Accueil</a><a class="bouton bouton-secondaire" href="#/offres?statut=active">Rechercher une offre</a>` })}</div>`));
  return "Page introuvable";
}
