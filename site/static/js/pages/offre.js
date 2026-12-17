// Écran 03 bis — Fiche offre (#/offres/{id}), nouvelle route. Lit GET /api/offres/{id_offre}.
// Le texte de l'annonce est affiché comme du texte (jamais interprété comme du HTML) ; un champ absent est signalé.
import { html, monter, dateCourte, urlSure } from "../dom.js";
import { api } from "../api.js";
import { gabaritAppli } from "../layout.js";
import { zoneChargement, messageErreurApi, message, badgeStatut, badgeSource, badgeContrat, badgeRome, origineRome,
  puces, icone } from "../composants.js";
import { nomSource, STATUTS, codeStatut, METHODES_ROME, CONFIANCES_ROME, MENTION_DISPONIBILITE } from "../libelles.js";
import { boutonFavori, boutonSuivi } from "../actions-offre.js";

/** Lien « Postuler » vers l'annonce d'origine : nouvel onglet annoncé, http/https seulement. */
export function lienOriginal(o, { principal = false } = {}) {
  const url = urlSure(o.url_offre);
  const source = nomSource(o.source);
  if (!url) return html`<span class="petit texte-2">Lien vers l'annonce d'origine non fourni par la source.</span>`;
  return html`<a class="bouton ${principal ? "bouton-primaire bouton-grand" : "bouton-secondaire"}" href="${url}" target="_blank" rel="noopener noreferrer">${principal ? `Postuler sur ${source}` : "Voir l'annonce originale"}${icone("externe", 16)}<span class="visuellement-cache"> (${source}, nouvel onglet)</span></a>`;
}

const nonRenseigne = html`<span class="texte-2">Non renseigné</span>`;

export async function afficher(ctx) {
  const id = ctx.params[0];
  const { lienRetourRecherche } = await import("./recherche.js");
  const retour = lienRetourRecherche();
  monter(ctx.app, gabaritAppli({ espace: "candidat", actif: "#/offres", fil: [["Candidat", "#/candidat"], ["Rechercher un emploi", retour], ["Fiche offre"]] },
    html`<div id="fiche" class="pile">${zoneChargement("Chargement de l'offre…", "liste", 8)}</div>`));
  const zone = document.getElementById("fiche");
  let o;
  try { o = await api.offre(id); } catch (e) {
    if (!ctx.actuelle() || e.annulee) return "Fiche offre";
    monter(zone, html`<h1>Fiche offre</h1>${messageErreurApi(e, { reessayer: e.statut === 404 ? null : "recharger" })}<p><a href="${retour}">← Retour aux résultats</a></p>`);
    zone.addEventListener("click", (ev) => { if (ev.target.closest("[data-action='recharger']")) window.dispatchEvent(new HashChangeEvent("hashchange")); });
    return "Offre introuvable";
  }
  if (!ctx.actuelle()) return "Fiche offre";
  const rome = origineRome(o);
  const lieu = [o.ville, o.departement ? `(${o.departement})` : null].filter(Boolean).join(" ");
  const statut = STATUTS[codeStatut(o.statut)];
  const publiee = dateCourte(o.date_publication);
  const collecte = dateCourte(o.date_reference_collecte);

  monter(zone, html`
    <p><a href="${retour}">${icone("retour", 16)} Retour aux résultats</a></p>
    <header class="pile-s">
      <span class="surtitre">${nomSource(o.source)}</span>
      <h1>${o.titre || "Intitulé non renseigné"}</h1>
      <p class="intro">${o.entreprise || "Employeur non renseigné"}${lieu || o.region ? html` · ${[lieu, o.region].filter(Boolean).join(", ")}` : ""}</p>
      <div class="ligne">${badgeStatut(o.statut)}${badgeContrat(o.contrat)}${badgeRome(o)}</div>
    </header>
    <div class="fiche-mise">
      <div class="pile">
        <section class="carte" aria-labelledby="t-annonce"><div class="carte-entete"><h2 id="t-annonce">L'annonce</h2>
          <p>Texte fourni par la source. WORKREPÈRE ne le réécrit pas.</p></div>
          ${o.description ? html`<div class="texte-annonce pre-ligne" tabindex="0" role="region" aria-label="Texte de l'annonce (zone défilante)">${o.description}</div>` : message({ type: "vide", titre: "Texte non fourni", texte: "La source ne transmet pas le texte de cette annonce : consultez l'annonce d'origine." })}
        </section>
        <section class="carte" aria-labelledby="t-comp"><div class="carte-entete"><h2 id="t-comp">Compétences détectées dans cette offre</h2>
          <p>Repérées par dictionnaire dans le texte de l'annonce. Distinctes des compétences génériques de la fiche ROME.</p></div>
          ${(o.competences || []).length ? puces(o.competences, "detectee") : message({ type: "vide", titre: "Aucune compétence détectée", texte: "Le dictionnaire de WORKREPÈRE n'a repéré aucune compétence dans ce texte ; cela ne veut pas dire que l'offre n'en demande pas." })}
        </section>
        <section class="carte" aria-labelledby="t-metier"><div class="carte-entete"><span class="surtitre">Le métier derrière l'offre</span><h2 id="t-metier">${rome.libelle || (rome.code ? `Fiche ${rome.code}` : "Aucun code ROME")}</h2></div>
          ${rome.type === "natif" ? html`<p>Code <strong>${rome.code}</strong>, fourni par la source (code ROME natif).</p>
            <div class="ligne"><a class="bouton bouton-secondaire" href="#/metiers/${rome.code}">Voir la fiche métier</a></div>` : ""}
          ${rome.type === "deduit" ? html`${message({ type: "attention", titre: "Correspondance estimée",
              texte: `Ce code n'a pas été attribué par le recruteur : WORKREPÈRE l'a déduit du métier indiqué par la source (${METHODES_ROME[o.methode_rome_enrichi] || o.methode_rome_enrichi || "méthode non précisée"} ; confiance ${CONFIANCES_ROME[o.confiance_rome_enrichi] || o.confiance_rome_enrichi || "non précisée"}). Le rattachement est fait par libellé, pas offre par offre : il peut être inexact pour cette annonce.` })}
            <p>Code <strong>${rome.code}</strong>${o.appellation_rome_enrichie ? html` · appellation estimée : ${o.appellation_rome_enrichie}` : ""}.</p>
            <div class="ligne"><a class="bouton bouton-secondaire" href="#/metiers/${rome.code}">Voir la fiche métier (correspondance estimée)</a></div>` : ""}
          ${rome.type === "aucun" ? html`<p>Cette annonce n'est rattachée à aucune fiche ROME : la source ne fournit pas de code et aucune correspondance sûre n'a été établie. Elle reste consultable normalement.</p>
            <div class="ligne"><a class="bouton bouton-discret" href="#/metiers">Explorer les métiers</a></div>` : ""}
        </section>
      </div>
      <aside class="pile" aria-label="Informations pratiques">
        <section class="carte pile" aria-labelledby="t-bref"><h2 id="t-bref">En bref</h2>
          <dl class="liste-def">
            <div><dt>Contrat</dt><dd>${o.contrat || nonRenseigne}</dd></div>
            <div><dt>Lieu</dt><dd>${[lieu, o.region].filter(Boolean).join(", ") || nonRenseigne}</dd></div>
            <div><dt>Diplôme visé</dt><dd>${o.niveau_diplome || nonRenseigne}</dd></div>
            <div><dt>Publiée le</dt><dd>${publiee || nonRenseigne}${o.qualite_date_publication && o.qualite_date_publication !== "renseignée" ? html` <span class="petit texte-2">(date ${o.qualite_date_publication})</span>` : ""}</dd></div>
            <div><dt>Salaire</dt><dd><span class="texte-2">Non renseigné par la source</span></dd></div>
          </dl>
          <div class="pile-s">${lienOriginal(o, { principal: true })}
            <p class="petit texte-2 mention-disponibilite">${MENTION_DISPONIBILITE}</p>
            <p class="petit texte-2">La candidature se fait sur le site d'origine. WORKREPÈRE ne transmet rien.</p>
            <div class="ligne">${boutonFavori(o)}${boutonSuivi(o)}</div>
            <p class="petit texte-2">Favoris et suivi : profil de démonstration, enregistrés sur cet appareil seulement.</p></div>
        </section>
        <section class="carte pile-s" aria-labelledby="t-source"><h2 id="t-source">Source et données</h2>
          <dl class="liste-def">
            <div><dt>Source</dt><dd>${badgeSource(o.source)}</dd></div>
            <div><dt>Collectée le</dt><dd>${collecte || nonRenseigne}</dd></div>
            <div><dt>Statut</dt><dd>${statut.detail}</dd></div>
            <div><dt>Code ROME</dt><dd>${rome.type === "natif" ? "Natif (fourni par la source)" : rome.type === "deduit" ? "Estimé par WORKREPÈRE (déduit)" : "Aucun"}</dd></div>
          </dl>
          <p class="mention-source">Un champ absent est signalé « non renseigné », jamais complété. Le statut est celui de la source à sa date de référence.</p>
        </section>
      </aside>
    </div>
    <div class="barre-postuler">${lienOriginal(o, { principal: true })}</div>`);
  return o.titre || "Fiche offre";
}
