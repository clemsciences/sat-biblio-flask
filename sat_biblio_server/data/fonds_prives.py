"""
Mise en forme JSON des fonds privés et de leurs éléments pour l'API.
"""
from sat_biblio_server.database.fonds_prives import FondsPriveDB, ElementFondsPriveDB, LIBELLES_NIVEAUX

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]


def _date(valeur):
    return valeur.isoformat() if valeur else None


def fonds_resume(fonds: FondsPriveDB, n_elements: int = None) -> dict:
    """Ce qu'il faut pour la liste des fonds."""
    resume = {
        "id": fonds.id,
        "code": fonds.code,
        "donateur": fonds.donateur,
        "date_entree": fonds.date_entree,
        "valide": fonds.valide,
    }
    if n_elements is not None:
        resume["n_elements"] = n_elements
    return resume


def fonds_complet(fonds: FondsPriveDB) -> dict:
    complet = fonds_resume(fonds)
    complet.update({
        "notice": fonds.notice,
        "conditions_acces": fonds.conditions_acces,
        "origin": fonds.origin,
        "ark_name": fonds.ark_name,
        "date_creation": _date(fonds.date_creation),
        "date_derniere_modification": _date(fonds.date_derniere_modification),
    })
    return complet


def element_noeud(element: ElementFondsPriveDB, cote: str = None) -> dict:
    """Un nœud d'arbre ou de fil d'Ariane : pas de texte long."""
    return {
        "id": element.id,
        "parent_id": element.parent_id,
        "niveau": element.niveau.value,
        "niveau_libelle": LIBELLES_NIVEAUX[element.niveau],
        "code": element.code,
        "intitule": element.intitule,
        "ordre": element.ordre,
        "cote": cote if cote is not None else element.cote,
    }


def element_complet(element: ElementFondsPriveDB) -> dict:
    complet = element_noeud(element)
    complet.update({
        "id_fonds": element.id_fonds,
        "description": element.description,
        "texte_source": element.texte_source,
        "valide": element.valide,
        "origin": element.origin,
        "ark_name": element.ark_name,
        "date_creation": _date(element.date_creation),
        "date_derniere_modification": _date(element.date_derniere_modification),
    })
    return complet


def arbre(fonds: FondsPriveDB, elements: list, n_notes: dict = None) -> list:
    """
    Construit l'arbre d'un fonds à partir de la liste plate de ses éléments, en
    une seule passe (pas une requête par nœud). Chaque nœud porte ses `enfants`
    et son nombre de notes (`n_notes`, d'après le dictionnaire id -> nombre).
    """
    n_notes = n_notes or {}
    noeuds = {e.id: element_noeud(e, cote="") for e in elements}
    for n in noeuds.values():
        n["enfants"] = []
        n["n_notes"] = n_notes.get(n["id"], 0)
    racines = []
    for e in sorted(elements, key=lambda x: (x.ordre, x.id)):
        noeud = noeuds[e.id]
        if e.parent_id in noeuds:
            noeuds[e.parent_id]["enfants"].append(noeud)
        else:
            racines.append(noeud)

    def calculer_cotes(liste, prefixe):
        for n in liste:
            n["cote"] = f"{prefixe} {n['code']}" if n["code"] else prefixe
            calculer_cotes(n["enfants"], n["cote"])

    calculer_cotes(racines, fonds.code)
    return racines
