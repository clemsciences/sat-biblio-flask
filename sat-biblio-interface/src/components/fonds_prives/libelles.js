// Libellés communs aux écrans des fonds privés.

// Beaucoup d'éléments importés n'ont qu'un numéro : on affiche alors leur
// niveau et leur code plutôt qu'une ligne vide.
export function libelleElement(element) {
  if (element.intitule && element.intitule.trim().length > 0) {
    return element.intitule;
  }
  return `${element.niveau_libelle || ""} ${element.code || ""}`.trim() || "Sans intitulé";
}

export function aUnIntitule(element) {
  return Boolean(element.intitule && element.intitule.trim().length > 0);
}
