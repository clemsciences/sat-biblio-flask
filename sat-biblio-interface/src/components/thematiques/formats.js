// Mise en forme commune aux thématiques, demandes, favoris et recherches enregistrées.

// Horodatage du serveur : UTC, sans fuseau.
export function dateHeure(iso) {
  return iso ? new Date(`${iso}Z`).toLocaleString("fr-FR", {dateStyle: "short", timeStyle: "short"}) : "";
}

// Date seule (AAAA-MM-JJ ou horodatage) : affichée sans changement de fuseau.
export function date(iso) {
  if (!iso) return "";
  const [a, m, j] = iso.slice(0, 10).split("-");
  return `${j}/${m}/${a}`;
}

export function messageErreur(e, defaut) {
  return e?.response?.data?.message || defaut;
}

export function taille(octets) {
  if (octets < 1024) return `${octets} o`;
  if (octets < 1024 * 1024) return `${Math.round(octets / 1024)} Ko`;
  return `${(octets / 1024 / 1024).toFixed(1)} Mo`;
}

export const TAILLE_MAX_FICHIER = 3 * 1024 * 1024;
export const EXTENSIONS_ACCEPTEES = [".jpg", ".jpeg", ".png", ".pdf", ".doc", ".docx", ".xls", ".xlsx"];

export const CANAUX = {
  courriel: "Courriel", telephone: "Téléphone", sur_place: "Sur place", courrier: "Courrier", autre: "Autre",
};
export const STATUTS = {recue: "Reçue", en_cours: "En cours", repondue: "Répondue"};

// Libellés des paramètres du catalogue (ListeEnregistrementComplet), pour résumer une recherche.
const LIBELLES_RECHERCHE = {
  cote: "Cote", title: "Titre", author: "Auteur", keywords: "Mots-clefs", lieu_publication: "Lieu",
  editeur: "Éditeur", annee_obtention_mode: "Année d'obtention", annee_publication_mode: "Année de publication",
  date_modif_mode: "Dernière modification",
};
const MODES = {before: "avant", after: "après", between: "entre"};
export const PARAMETRES_ADMIN = ["date_modif_mode", "date_modif", "date_modif_min", "date_modif_max"];

function decode(valeur) {
  try {
    return decodeURIComponent(valeur);
  } catch {
    return valeur;
  }
}

function plage(p, cleMode, prefixe) {
  const mode = p[cleMode];
  if (mode === "between") return `entre ${p[`${prefixe}_min`] || "…"} et ${p[`${prefixe}_max`] || "…"}`;
  return `${MODES[mode] || mode} ${p[prefixe] || "…"}`;
}

// Résumé lisible d'une recherche ; masque les critères réservés aux administrateurs si besoin.
export function resumeRecherche(parametres, estAdmin) {
  const p = parametres || {};
  const morceaux = [];
  for (const cle of ["cote", "title", "author", "keywords", "lieu_publication", "editeur"]) {
    if (p[cle]) morceaux.push(`${LIBELLES_RECHERCHE[cle]} : ${decode(p[cle])}`);
  }
  if (p.annee_obtention_mode) {
    morceaux.push(`${LIBELLES_RECHERCHE.annee_obtention_mode} ${plage(p, "annee_obtention_mode", "annee_obtention_year")}`);
  }
  if (p.annee_publication_mode) {
    morceaux.push(`${LIBELLES_RECHERCHE.annee_publication_mode} ${plage(p, "annee_publication_mode", "annee_publication_year")}`);
  }
  if (estAdmin && p.date_modif_mode) {
    morceaux.push(`${LIBELLES_RECHERCHE.date_modif_mode} ${plage(p, "date_modif_mode", "date_modif")}`);
  }
  if (p.sortBy) morceaux.push(`tri : ${p.sortBy}${p.sortDesc === "true" ? " (décroissant)" : ""}`);
  if (p.page && p.page !== "1") morceaux.push(`page ${p.page}`);
  return morceaux.length ? morceaux.join(" · ") : "Tout le catalogue";
}

// Paramètres à rouvrir dans le catalogue : sans les critères réservés aux administrateurs si on n'en est pas un.
export function parametresPourCatalogue(parametres, estAdmin) {
  const p = {...(parametres || {})};
  if (!estAdmin) PARAMETRES_ADMIN.forEach((cle) => delete p[cle]);
  return p;
}
