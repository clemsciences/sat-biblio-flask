"""
Références, citations et liens Gallica d'une page de bulletin.

Une page indexée n'a d'intérêt pour un chercheur que s'il peut la citer et la
vérifier sur la source. Ce module produit, à partir d'un document de l'index
``bulletins_pages`` :

* la **référence** au style de la Société (« Bulletin de la Société
  archéologique de Touraine, t. XX, 1er trimestre, 1915, p. 39 ») ;
* la **citation** complète, référence suivie du lien Gallica et de la date de
  consultation ;
* les **liens Gallica** de vérification.

Le numéro de vue Gallica n'est connu que pour une partie du corpus : la
récupération océrisée n'a conservé que les vues porteuses de texte, et le
décalage qui en résulte n'a pas été reconstitué faute d'interroger à nouveau
Gallica (cf. ``gallica/indexation/vues.py``). Quand il manque, on renvoie le
lien du fascicule plutôt qu'un lien de vue faux.
"""
import datetime

BASE_ARK = "https://gallica.bnf.fr/ark:/12148"

_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet",
         "août", "septembre", "octobre", "novembre", "décembre")


def date_en_toutes_lettres(jour: datetime.date | None = None) -> str:
    """« 18 août 2026 », sans dépendre de la locale du serveur."""
    jour = jour or datetime.date.today()
    return f"{jour.day} {_MOIS[jour.month - 1]} {jour.year}"


def liens_gallica(page: dict) -> dict:
    """Liens de vérification : le fascicule, et la vue précise si elle est connue."""
    ark = page.get("ark", "")
    vue = page.get("vue_gallica")
    liens = {
        "document": f"{BASE_ARK}/{ark}",
        "vue": None,
        "image": None,
        "vue_exacte": bool(page.get("vue_exacte")),
    }
    if vue:
        liens["vue"] = f"{BASE_ARK}/{ark}/f{vue}.item"
        liens["image"] = f"https://gallica.bnf.fr/iiif/ark:/12148/{ark}/f{vue}/full/full/0/native.jpg"
    return liens


def reference(page: dict) -> str:
    """Référence bibliographique de la page, sans lien ni date de consultation."""
    morceaux = [page.get("titre_fascicule") or "Bulletin de la Société archéologique de Touraine"]
    numero = page.get("numero_page_affiche")
    if numero:
        morceaux.append(f"p. {numero}")
    return ", ".join(morceaux)


def citation(page: dict, jour: datetime.date | None = None) -> str:
    """Citation prête à l'emploi, au style de la Société."""
    liens = liens_gallica(page)
    url = liens["vue"] or liens["document"]
    return (f"{reference(page)}. En ligne sur Gallica : {url} "
            f"(consulté le {date_en_toutes_lettres(jour)}).")


def citation_extrait(page: dict, extrait: str, jour: datetime.date | None = None) -> str:
    """Citation d'un passage sélectionné dans la page."""
    extrait = " ".join(extrait.split()).strip(" «»\"")
    return f"« {extrait} », {citation(page, jour)}"
