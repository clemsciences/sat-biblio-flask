"""
Exports d'une liste de favoris :

- Excel au format du catalogue (mêmes colonnes que l'export de la recherche du catalogue) ;
- PDF pour préparer une exposition ou un projet : titre et description de la liste,
  puis une notice par ouvrage, avec ou sans les notes personnelles.
"""
import datetime
import io
import os
import re
import tempfile

from sat_biblio_server.managers.catalogue_manager import Catalogue2025, Catalogue2025Row
from sat_biblio_server.managers.export_manager import ExportCatalogueManager

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "fonts")


def nom_de_fichier(nom_liste, extension):
    base = re.sub(r"[^A-Za-z0-9À-ÿ_-]+", "-", nom_liste).strip("-")[:60] or "liste"
    return f"liste-{base}.{extension}"


def excel(liste, favoris):
    """Contenu du fichier Excel (bytes)."""
    catalogue = Catalogue2025()
    catalogue.rows = [Catalogue2025Row(f.enregistrement) for f in favoris]
    # Titre d'onglet Excel : 31 caractères au plus, sans []:*?/\
    titre = re.sub(r"[\[\]:*?/\\]", " ", liste.nom).strip()[:31] or "Liste"
    with tempfile.TemporaryDirectory() as dossier:
        chemin = ExportCatalogueManager.export_2025(dossier, catalogue, "liste-", titre, False)
        with open(chemin, "rb") as f:
            return f.read()


def _auteurs(reference):
    if reference is None:
        return ""
    return reference.authors_form or ", ".join(
        f"{a.first_name or ''} {a.family_name or ''}".strip() for a in reference.authors)


def pdf(liste, favoris, avec_notes):
    """Contenu du PDF (bytes)."""
    from fpdf import FPDF

    document = FPDF(format="A4")
    document.set_margins(20, 18, 20)
    document.set_auto_page_break(True, margin=18)
    document.set_title(liste.nom)

    regular = os.path.join(FONTS_DIR, "DejaVuSans.ttf")
    bold = os.path.join(FONTS_DIR, "DejaVuSans-Bold.ttf")
    unicode = os.path.exists(regular) and os.path.exists(bold)
    if unicode:
        document.add_font("DejaVu", "", regular)
        document.add_font("DejaVu", "B", bold)
        famille = "DejaVu"
    else:
        famille = "Helvetica"

    def propre(valeur):
        texte = "" if valeur is None else str(valeur).strip()
        if not unicode:
            texte = texte.encode("latin-1", "replace").decode("latin-1")
        return texte

    document.add_page()
    document.set_font(famille, "", 9)
    document.set_text_color(90, 90, 90)
    document.cell(0, 5, propre("Société archéologique de Touraine — Bibliothèque"), new_x="LMARGIN", new_y="NEXT")
    document.set_text_color(0, 0, 0)
    document.ln(2)
    document.set_font(famille, "B", 16)
    document.multi_cell(0, 8, propre(liste.nom), new_x="LMARGIN", new_y="NEXT")
    if liste.description:
        document.ln(1)
        document.set_font(famille, "", 10)
        document.multi_cell(0, 5, propre(liste.description), new_x="LMARGIN", new_y="NEXT")
    document.ln(1)
    document.set_font(famille, "", 9)
    document.set_text_color(90, 90, 90)
    n = len(favoris)
    document.cell(0, 5, propre(f"{n} ouvrage{'s' if n > 1 else ''} — "
                               f"liste éditée le {datetime.date.today().strftime('%d/%m/%Y')}"),
                  new_x="LMARGIN", new_y="NEXT")
    document.set_text_color(0, 0, 0)
    document.ln(3)

    for favori in favoris:
        enregistrement = favori.enregistrement
        reference = enregistrement.reference
        if document.will_page_break(22):
            document.add_page()
        document.set_draw_color(200, 200, 200)
        document.line(document.l_margin, document.get_y(), document.w - document.r_margin, document.get_y())
        document.ln(2)
        document.set_font(famille, "B", 11)
        titre = reference.titre if reference is not None else ""
        document.multi_cell(0, 5.5, propre(f"{enregistrement.cote or '—'}   {titre}"), new_x="LMARGIN", new_y="NEXT")
        document.set_font(famille, "", 10)
        auteurs = _auteurs(reference)
        if auteurs:
            document.multi_cell(0, 5, propre(auteurs), new_x="LMARGIN", new_y="NEXT")
        if reference is not None:
            edition = ", ".join(propre(v) for v in (reference.lieu_edition, reference.editeur, reference.annee)
                                if v and str(v).strip())
            if edition:
                document.set_text_color(70, 70, 70)
                document.multi_cell(0, 5, edition, new_x="LMARGIN", new_y="NEXT")
                document.set_text_color(0, 0, 0)
        if avec_notes and favori.note:
            document.ln(1)
            document.set_font(famille, "", 9)
            document.set_fill_color(245, 245, 245)
            document.multi_cell(0, 4.5, propre(favori.note), fill=True, new_x="LMARGIN", new_y="NEXT")
        document.ln(3)

    sortie = io.BytesIO()
    document.output(sortie)
    return sortie.getvalue()
