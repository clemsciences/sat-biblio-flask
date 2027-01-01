// Horaires d'ouverture habituels de la bibliothèque, par jour de la semaine (0 = dimanche).
// Les mêmes sont écrits dans SatSubscription.vue et sat_subscription_routes.py (moyens de paiement).
export const HORAIRES = {2: "18h-21h", 3: "10h-13h", 6: "10h-13h"};

export const JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"];

const deuxChiffres = (n) => String(n).padStart(2, "0");

/** Le jour qu'il est à Tours, sous la forme « 2027-01-15 ». */
export function aujourdHui(maintenant = new Date()) {
  return maintenant.toLocaleDateString("sv-SE", {timeZone: "Europe/Paris"});
}

/**
 * Les semaines (du lundi au dimanche) du mois situé `decalage` mois après celui de `jour`.
 * Chaque case est null hors du mois, sinon {date, numero, horaire, fermeture, ouvertures}.
 * Une fermeture n'annule que l'horaire habituel : une ouverture exceptionnelle reste affichée.
 */
export function calendrierDuMois(jour, decalage, fermetures = [], ouvertures = []) {
  const [annee, mois] = jour.split("-").map(Number);
  const premier = new Date(Date.UTC(annee, mois - 1 + decalage, 1));
  const a = premier.getUTCFullYear(), m = premier.getUTCMonth();
  const nombreDeJours = new Date(Date.UTC(a, m + 1, 0)).getUTCDate();
  const cases = Array((premier.getUTCDay() + 6) % 7).fill(null);
  for (let numero = 1; numero <= nombreDeJours; numero++) {
    const date = `${a}-${deuxChiffres(m + 1)}-${deuxChiffres(numero)}`;
    cases.push({
      date, numero,
      horaire: HORAIRES[new Date(Date.UTC(a, m, numero)).getUTCDay()] || null,
      fermeture: fermetures.find((f) => f.date_debut <= date && date <= f.date_fin) || null,
      ouvertures: ouvertures.filter((o) => o.date === date),
    });
  }
  while (cases.length % 7) cases.push(null);
  const semaines = [];
  for (let i = 0; i < cases.length; i += 7) semaines.push(cases.slice(i, i + 7));
  return {titre: premier.toLocaleDateString("fr-FR", {month: "long", year: "numeric", timeZone: "UTC"}), semaines};
}

export function dateLisible(date) {
  return new Date(`${date}T00:00:00Z`).toLocaleDateString(
    "fr-FR", {weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC"});
}

export function periodeLisible({date_debut, date_fin}) {
  return date_debut === date_fin ? `le ${dateLisible(date_debut)}`
    : `du ${dateLisible(date_debut)} au ${dateLisible(date_fin)}`;
}

/** « 14:30 » → « 14h30 », « 18:00 » → « 18h ». */
export function heureLisible(heure) {
  const [h, m] = heure.split(":");
  return `${Number(h)}h${m === "00" ? "" : m}`;
}

export function horaireHabituel(date) {
  return HORAIRES[new Date(`${date}T00:00:00Z`).getUTCDay()] || null;
}

/** La phrase qui annonce une fermeture, l'annulation d'un horaire habituel ou une ouverture. */
export function annonce(exception) {
  const motif = exception.motif ? ` : ${exception.motif}` : "";
  if (exception.date) {
    return `Ouverture exceptionnelle le ${dateLisible(exception.date)}, `
      + `${heureLisible(exception.heure_debut)}-${heureLisible(exception.heure_fin)}${motif}`;
  }
  const horaire = exception.date_debut === exception.date_fin && horaireHabituel(exception.date_debut);
  return horaire ? `Pas d'ouverture le ${dateLisible(exception.date_debut)} (${horaire} d'habitude)${motif}`
    : `Fermé ${periodeLisible(exception)}${motif}`;
}
