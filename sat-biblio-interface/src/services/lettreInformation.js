/** Le mois précédent, sous la forme « 2026-12 ». */
export function moisPrecedent(jour = new Date()) {
  const date = new Date(jour.getFullYear(), jour.getMonth() - 1, 1);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

/** Retire la mise en forme Markdown d'une note de version : la lettre part en texte simple. */
export function texteSimple(markdown) {
  return (markdown || "")
    .replace(/\r\n/g, "\n")
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/^(\s*)[-*+]\s+/gm, "$1• ")
    .replace(/!?\[([^\]]+)]\((https?:[^)\s]+)\)/g, "$1 ($2)")
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/`([^`\n]+)`/g, "$1")
    .trim();
}

/** Les notes de version publiées pendant le mois, de la plus ancienne à la plus récente. */
export function notesDuMois(releases, mois) {
  return (releases || [])
    .filter((r) => !r.draft && !r.prerelease && moisLocal(r.published_at) === mois)
    .sort((a, b) => a.published_at.localeCompare(b.published_at))
    .map((r) => `${r.name || r.tag_name}\n${texteSimple(r.body)}`.trim())
    .join("\n\n");
}

function moisLocal(date) {
  return date ? new Date(date).toLocaleDateString("sv-SE", {timeZone: "Europe/Paris"}).slice(0, 7) : "";
}
