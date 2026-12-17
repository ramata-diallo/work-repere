// WORKREPÈRE — rendu sécurisé. Toute valeur interpolée dans html`…` est échappée : aucun HTML venu des sources
// (titres, descriptions, employeurs) n'est jamais injecté tel quel. Seuls les fragments produits par html`…` passent.

const ECHAP = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const echapper = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ECHAP[c]);

class Fragment {
  constructor(s) { this.s = s; }
  toString() { return this.s; }
}

function rendre(v) {
  if (v instanceof Fragment) return v.s;
  if (Array.isArray(v)) return v.map(rendre).join("");
  if (v === null || v === undefined || v === false || v === true) return "";
  return echapper(v);
}

export function html(chaines, ...valeurs) {
  let sortie = chaines[0];
  valeurs.forEach((v, i) => { sortie += rendre(v) + chaines[i + 1]; });
  return new Fragment(sortie);
}

/** Fragment de confiance écrit dans le code du site (icônes SVG statiques) ; jamais pour une donnée. */
export const constant = (s) => new Fragment(s);

export function monter(element, contenu) {
  if (element) element.innerHTML = rendre(contenu);
}

/** Lien externe : seuls http et https sont acceptés (contrôlé aussi au nettoyage). */
export function urlSure(url) {
  try {
    const u = new URL(String(url));
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch { return null; }
}

const NF = new Intl.NumberFormat("fr-FR");
export const nombre = (n) => (n === null || n === undefined || Number.isNaN(n) ? "—" : NF.format(n).replace(/ /g, " "));
export function pourcentage(part, total, decimales = 1) {
  if (!total) return "—";
  const v = (100 * part) / total;
  return new Intl.NumberFormat("fr-FR", { minimumFractionDigits: v < 1 && v > 0 ? 2 : decimales, maximumFractionDigits: v < 1 && v > 0 ? 2 : decimales }).format(v) + " %";
}
export function dateCourte(iso) {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" });
}

/** Identifiant unique pour relier libellés, aides et erreurs (aria-describedby). */
let compteur = 0;
export const idUnique = (prefixe = "wr") => `${prefixe}-${++compteur}`;

/** Annonce aux technologies d'assistance (région live unique de la page). */
export function annoncer(texte) {
  const zone = document.getElementById("annonces");
  if (!zone) return;
  zone.textContent = "";
  window.setTimeout(() => { zone.textContent = texte; }, 60);
}
