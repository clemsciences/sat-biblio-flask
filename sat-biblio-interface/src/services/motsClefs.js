// Mots-clefs de l'aide à la recherche : mêmes règles que le serveur (sat_biblio_server/data/mots_clefs.py).
import {getBookRecordsKeywords} from "@/services/api";

const ANCIEN_SEPARATEUR = /\s{2,}|[;,]/;

// Forme de comparaison : sans accents, ni casse, ni ponctuation.
export function cle(terme) {
  return (terme || "").toLowerCase().replace(/œ/g, "oe").replace(/æ/g, "ae")
    .normalize("NFKD").replace(/\p{M}/gu, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

// Les termes sont séparés par une espace, et les composés ont des tirets (« vie-quotidienne »). Les notices pas
// encore converties les séparent par deux espaces, une virgule ou un point-virgule : une espace seule y fait
// partie d'un terme. Ils gardent la forme saisie ; seule la répétition d'une même forme est retirée.
export function decouper(texte) {
  const propre = (texte || "").trim();
  const termes = propre.split(ANCIEN_SEPARATEUR.test(propre) ? ANCIEN_SEPARATEUR : /\s/).map((terme) => terme.replace(/\s+/g, " ").trim());
  return [...new Set(termes.filter(Boolean))];
}

// Une espace entre les termes, ou deux tant qu'un terme contient une espace.
export function joindre(termes) {
  return termes.join(termes.some((terme) => terme.includes(" ")) ? "  " : " ");
}

// Critère du filtre qui ne trouve que ce mot-clef entier, sous cette forme exacte.
export function critereExact(terme) {
  return `"${terme.replace(/"/g, "")}"`;
}

// Route du catalogue filtré sur ce mot-clef (le catalogue décode lui-même ses paramètres).
export function routeCatalogue(terme) {
  return {name: "catalogue", query: {keywords: encodeURIComponent(critereExact(terme))}};
}

// Mots-clefs déjà employés, du plus fréquent au plus rare : [{text, count, cle}]. Sans réponse du serveur,
// null : la saisie reste possible, sans suggestions.
export async function chargerMotsClefs() {
  try {
    const response = await getBookRecordsKeywords();
    if (!response.data.success) return null;
    return response.data.keywords
      .map((mot) => ({...mot, cle: cle(mot.text)}))
      .sort((a, b) => b.count - a.count || a.text.localeCompare(b.text));
  } catch (erreur) {
    console.error(erreur);
    return null;
  }
}

// Mots-clefs dont chaque mot saisi commence un mot ; d'abord ceux qui commencent par la saisie.
export function suggerer(motsClefs, saisie, {exclus = [], maximum = 10} = {}) {
  const recherche = cle(saisie);
  if (!recherche) return [];
  const mots = recherche.split(" ");
  const trouves = (motsClefs || []).filter((mot) => !exclus.includes(mot.text)
    && mots.every((m) => ` ${mot.cle}`.includes(` ${m}`)));
  const debute = (mot) => mot.cle.startsWith(recherche);
  return [...trouves.filter(debute), ...trouves.filter((mot) => !debute(mot))].slice(0, maximum);
}

export function estConnu(motsClefs, terme) {
  return (motsClefs || []).some((mot) => mot.text === terme);
}

// Mots-clefs qui se ressemblent, à vérifier un par un : [{raison, mots}]. « graphie » : mêmes lettres, à la
// casse, aux accents et à la ponctuation près ; « pluriel » : aussi à un « s » ou un « x » final près.
export function groupesSemblables(motsClefs) {
  const groupes = new Map();
  for (const mot of motsClefs || []) {
    const singulier = mot.cle.replace(/(\p{L}{3,})[sx](?= |$)/gu, "$1");
    if (singulier) groupes.set(singulier, [...(groupes.get(singulier) || []), mot]);
  }
  const total = (groupe) => groupe.mots.reduce((somme, mot) => somme + mot.count, 0);
  return [...groupes.values()].filter((mots) => mots.length > 1)
    .map((mots) => ({raison: mots.every((mot) => mot.cle === mots[0].cle) ? "graphie" : "pluriel", mots}))
    .sort((a, b) => (a.raison !== "graphie") - (b.raison !== "graphie") || total(b) - total(a));
}
