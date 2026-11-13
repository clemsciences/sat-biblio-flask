/**
 * Utilitaires de la recherche dans les bulletins océrisés.
 */

// Balises neutres posées par l'API autour des mots trouvés (voir
// sat_biblio_server/routes/bulletin_routes.py). Le texte océrisé n'est jamais
// du HTML de confiance : on l'échappe d'abord, on ne réintroduit que <mark>.
const DEBUT_SURLIGNAGE = "«««";
const FIN_SURLIGNAGE = "»»»";

export function echapperHtml(texte) {
  return String(texte ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/**
 * Convertit un extrait renvoyé par l'API en HTML sûr, mots trouvés surlignés.
 */
export function surlignerExtrait(extrait) {
  return echapperHtml(extrait)
    .split(DEBUT_SURLIGNAGE).join("<mark>")
    .split(FIN_SURLIGNAGE).join("</mark>");
}

/**
 * Citation d'un passage sélectionné, au même style que celle de l'API.
 */
export function citerExtrait(extrait, citationPage) {
  const passage = String(extrait ?? "").replace(/\s+/g, " ").trim().replace(/^[«»"\s]+|[«»"\s]+$/g, "");
  if (!passage) {
    return citationPage;
  }
  return `« ${passage} », ${citationPage}`;
}

/**
 * Libellé lisible d'une facette (« 17 » -> « XVIIe siècle »).
 */
export function libelleSiecle(siecle) {
  const romains = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
    "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"];
  const numero = Number(siecle);
  const romain = romains[numero] || siecle;
  return `${romain}${numero === 1 ? "er" : "e"} siècle`;
}
