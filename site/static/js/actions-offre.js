// WORKREPÈRE — actions de démonstration sur une offre : favori et suivi de candidature simulé (profil fictif actif,
// stockage local du navigateur, voir demo.js). Rien n'est transmis à un recruteur ni à un serveur.
import { html } from "./dom.js";
import { annoncer } from "./dom.js";
import { icone } from "./composants.js";
import { resumeOffre, estFavori, basculerFavori, candidature, ajouterCandidature, STATUTS_CANDIDATURE } from "./demo.js";

const donnees = (o) => JSON.stringify(resumeOffre(o));

/** Bouton cœur : enregistre ou retire l'offre des favoris du profil fictif actif. */
export function boutonFavori(o, { compact = false } = {}) {
  const actif = estFavori(o.id_offre);
  return html`<button type="button" class="bouton ${compact ? "bouton-icone" : "bouton-secondaire"} bouton-favori" data-favori="${o.id_offre}" data-offre="${donnees(o)}" aria-pressed="${String(actif)}">${icone("coeur", 18)}<span class="${compact ? "visuellement-cache" : ""}" data-libelle-favori>${actif ? "Dans mes favoris" : "Ajouter aux favoris"}</span>${compact ? html`<span class="visuellement-cache"> : ${o.titre || "offre"}</span>` : ""}</button>`;
}

/** Suivi de candidature simulé : crée une ligne « Candidature envoyée » que le candidat fera évoluer. */
export function boutonSuivi(o) {
  const c = candidature(o.id_offre);
  if (c) return html`<a class="bouton bouton-discret" href="#/candidat/candidatures">Suivi : ${STATUTS_CANDIDATURE[c.statut_suivi]} ${icone("fleche", 16)}</a>`;
  return html`<button type="button" class="bouton bouton-discret" data-suivre="${o.id_offre}" data-offre="${donnees(o)}">Suivre ma candidature <span class="petit texte-2">(simulation)</span></button>`;
}

document.addEventListener("click", (e) => {
  const fav = e.target.closest("[data-favori]");
  if (fav) {
    const ajoute = basculerFavori(JSON.parse(fav.dataset.offre));
    for (const b of document.querySelectorAll(`[data-favori="${CSS.escape(fav.dataset.favori)}"]`)) {
      b.setAttribute("aria-pressed", String(ajoute));
      const lib = b.querySelector("[data-libelle-favori]");
      if (lib) lib.textContent = ajoute ? "Dans mes favoris" : "Ajouter aux favoris";
    }
    annoncer(ajoute ? "Offre ajoutée aux favoris du profil de démonstration." : "Offre retirée des favoris.");
    return;
  }
  const suivre = e.target.closest("[data-suivre]");
  if (suivre) {
    ajouterCandidature(JSON.parse(suivre.dataset.offre));
    suivre.outerHTML = String(html`<a class="bouton bouton-discret" href="#/candidat/candidatures">Suivi : ${STATUTS_CANDIDATURE.envoyee} ${icone("fleche", 16)}</a>`);
    annoncer("Candidature simulée ajoutée au suivi. Rien n'a été transmis au recruteur.");
  }
});
