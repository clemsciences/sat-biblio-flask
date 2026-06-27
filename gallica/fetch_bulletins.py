"""
Récupère le texte OCR de tous les bulletins de la Société Archéologique de Touraine
disponibles sur Gallica (ark:/12148/cb34429572f).

Méthode : API Issues (liste des fascicules) + RequestDigitalElement ALTO (texte OCR page par page)

Utilisation :
    python fetch_bulletins.py

Les fichiers .txt sont écrits dans le dossier ./textes/
"""

import re
import sys
import time
from pathlib import Path
import xml.etree.ElementTree as ET

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PERIODICAL_ARK = "cb34429572f"

ISSUES_URL     = "https://gallica.bnf.fr/services/Issues"
PAGINATION_URL = "https://gallica.bnf.fr/services/Pagination"
ALTO_URL       = "https://gallica.bnf.fr/RequestDigitalElement"

OUTPUT_DIR = Path(__file__).parent / "textes"
OUTPUT_DIR.mkdir(exist_ok=True)

DELAY_SHORT = 10.0   # entre pages ALTO
DELAY_LONG  = 10.0   # entre fascicules

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_xml(content: bytes) -> ET.Element:
    """Parse XML en forçant UTF-8 (les fichiers ALTO de Gallica déclarent
    ISO-8859-1 mais sont en réalité encodés en UTF-8)."""
    fixed = re.sub(rb'encoding=["\']ISO-8859-1["\']', b'encoding="UTF-8"', content)
    return ET.fromstring(fixed)


def get(url, params=None, retries=4) -> requests.Response:
    """GET avec retry automatique sur 429 (rate limit) et erreurs réseau."""
    for attempt in range(retries):
        r = requests.get(url, params=params, headers=HEADERS, timeout=30)
        if r.status_code == 429:
            wait = 10 * (attempt + 1)
            print(f"    [429 rate limit] attente {wait}s avant retry {attempt + 1}/{retries}...")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"Échec après {retries} tentatives : {url}")


# ---------------------------------------------------------------------------
# Étape 1 : liste des années
# ---------------------------------------------------------------------------

def get_years() -> list[str]:
    root = parse_xml(get(ISSUES_URL, {"ark": f"ark:/12148/{PERIODICAL_ARK}/date"}).content)
    return sorted({el.text for el in root.findall("year") if el.text})


# ---------------------------------------------------------------------------
# Étape 2 : ARKs des fascicules pour une année
# ---------------------------------------------------------------------------

def get_issue_arks(year: str) -> list[tuple[str, str]]:
    """Retourne une liste de (ark, label) pour l'année donnée."""
    root = parse_xml(
        get(ISSUES_URL, {"ark": f"ark:/12148/{PERIODICAL_ARK}/date", "date": year}).content
    )
    return [(el.get("ark"), el.text.strip()) for el in root.findall("issue") if el.get("ark")]


# ---------------------------------------------------------------------------
# Étape 3 : nombre de pages d'un fascicule
# ---------------------------------------------------------------------------

def get_nb_pages(ark: str) -> int:
    root = parse_xml(get(PAGINATION_URL, {"ark": f"ark:/12148/{ark}"}).content)
    nb = root.findtext(".//nbVueImages")
    return int(nb) if nb else 0


# ---------------------------------------------------------------------------
# Étape 4 : texte OCR d'une page via ALTO
# ---------------------------------------------------------------------------

def get_page_text(ark: str, page: int) -> str:
    r = get(ALTO_URL, {"O": ark, "E": "ALTO", "Deb": page})
    root = parse_xml(r.content)
    words = [el.get("CONTENT", "") for el in root.iter() if el.tag.endswith("String")]
    return " ".join(words)


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------

def main():
    print(f"Périodique : ark:/12148/{PERIODICAL_ARK}")
    print(f"Dossier de sortie : {OUTPUT_DIR.resolve()}\n")

    years = get_years()
    print(f"{len(years)} années : {years[0]} → {years[-1]}\n")

    downloaded = skipped = errors = 0
    seen_arks: set[str] = set()

    for year in years:
        try:
            issues = get_issue_arks(year)
        except Exception as exc:
            print(f"[{year}] Erreur lors de la récupération des fascicules : {exc}")
            errors += 1
            time.sleep(DELAY_LONG)
            continue

        new_issues = [(ark, label) for ark, label in issues if ark not in seen_arks]
        seen_arks.update(ark for ark, _ in new_issues)

        for ark, label in new_issues:
            output_path = OUTPUT_DIR / f"{year}_{ark}.txt"

            if output_path.exists():
                print(f"  [{year}] DÉJÀ PRÉSENT : {output_path.name}")
                skipped += 1
                continue

            # Nombre de pages
            try:
                time.sleep(DELAY_SHORT)
                nb_pages = get_nb_pages(ark)
            except Exception as exc:
                print(f"  [{year}] {ark} — impossible de lire la pagination : {exc}")
                errors += 1
                continue

            print(f"  [{year}] {ark} — {nb_pages} pages  ({label})")

            # Texte page par page
            pages_text = []
            failed_pages = 0
            for page in range(1, nb_pages + 1):
                try:
                    time.sleep(DELAY_SHORT)
                    text = get_page_text(ark, page)
                    if text.strip():
                        pages_text.append(text)
                except Exception as exc:
                    failed_pages += 1
                    if failed_pages <= 3:
                        print(f"    page {page} : {exc}")
                    continue

                if page % 50 == 0:
                    print(f"    {page}/{nb_pages} pages traitées...")

            full_text = "\n".join(pages_text)
            if full_text.strip():
                output_path.write_text(full_text, encoding="utf-8")
                print(f"    → sauvegardé ({len(full_text):,} caractères, {failed_pages} pages en erreur)")
                downloaded += 1
            else:
                print(f"    → aucun texte OCR disponible")
                errors += 1

            time.sleep(DELAY_LONG)

    print(f"\nTerminé — {downloaded} téléchargés, {skipped} déjà présents, {errors} erreurs.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrompu par l'utilisateur.")
        sys.exit(0)
