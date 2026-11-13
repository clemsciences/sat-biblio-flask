"""
Recherche plein texte dans les bulletins et mémoires océrisés de la SAT.

Le corpus (texte océrisé par la BnF puis post-corrigé, cf. ``gallica/``) est
indexé page par page dans Meilisearch. L'API relaie les requêtes des bénévoles :
le navigateur n'atteint jamais le moteur directement et ne reçoit aucune clé.

Toutes les routes exigent une connexion : l'accès restreint aux bénévoles
authentifiés est l'un des fondements de l'analyse juridique du projet
(cf. ``gallica/RIGHTS.md``).
"""
from flask import request

from sat_biblio_server import sat_biblio, json_result
from sat_biblio_server.data.citation import citation, liens_gallica, reference
from sat_biblio_server.routes import validation_connexion_et_retour_defaut
from sat_biblio_server.routes.utils import get_pagination
from sat_biblio_server.services import meili

# Balises neutres : le texte océrisé est réinjecté dans la page par l'interface,
# qui l'échappe avant de convertir ces marqueurs en <mark>.
DEBUT_SURLIGNAGE = "«««"
FIN_SURLIGNAGE = "»»»"

TAILLE_MAX = 50
FACETTES = ["annee", "type_publication", "lieux", "personnes", "sujets", "siecles", "periodes"]

# Filtres à valeurs multiples : ?lieu=Tours&lieu=Chinon
_FILTRES_LISTE = {"lieu": "lieux", "personne": "personnes", "sujet": "sujets",
                  "siecle": "siecles", "periode": "periodes", "ark": "ark",
                  "type_publication": "type_publication"}


def _filtres(args) -> list[str]:
    """Traduit les paramètres de requête en expression de filtre Meilisearch."""
    filtres = []
    for parametre, attribut in _FILTRES_LISTE.items():
        valeurs = [v for v in args.getlist(parametre) if v.strip()]
        if valeurs:
            # Plusieurs valeurs d'un même critère se cumulent en OU.
            filtres.append("(" + " OR ".join(
                f"{attribut} = {meili.echapper(v)}" for v in valeurs) + ")")

    for parametre, expression in (("annee_min", "annee >= {}"), ("annee_max", "annee <= {}")):
        valeur = args.get(parametre, "").strip()
        if valeur.isdigit():
            filtres.append(expression.format(int(valeur)))

    # Recouvrement d'intervalles : une page « parle de » la période demandée dès
    # que sa propre fourchette chronologique la croise.
    periode_min, periode_max = args.get("periode_min", ""), args.get("periode_max", "")
    if periode_max.lstrip("-").isdigit():
        filtres.append(f"periode_debut <= {int(periode_max)}")
    if periode_min.lstrip("-").isdigit():
        filtres.append(f"periode_fin >= {int(periode_min)}")
    return filtres


def _resultat(page: dict) -> dict:
    """Met en forme un document de l'index pour l'interface."""
    formate = page.get("_formatted", {})
    return {
        "id": page.get("id"),
        "ark": page.get("ark"),
        "annee": page.get("annee"),
        "type_publication": page.get("type_publication"),
        "titre_fascicule": page.get("titre_fascicule"),
        "ordre_ocr": page.get("ordre_ocr"),
        "numero_page": page.get("numero_page_affiche"),
        "numero_page_estime": page.get("numero_page_estime"),
        "extrait": formate.get("texte", ""),
        "personnes": page.get("personnes", []),
        "lieux": page.get("lieux", []),
        "sujets": page.get("sujets", []),
        "siecles": page.get("siecles", []),
        "periodes": page.get("periodes", []),
        "reference": reference(page),
        "liens": liens_gallica(page),
    }


@sat_biblio.route("/bulletins/recherche/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def recherche_bulletins():
    """
    Recherche plein texte dans les pages des bulletins.

    Paramètres : ``q``, ``lieu``/``personne``/``sujet``/``siecle``/``periode``
    (répétables), ``ark``, ``type_publication``, ``annee_min``, ``annee_max``,
    ``periode_min``, ``periode_max``, plus la pagination habituelle
    (``page``, ``size``, ``sortBy``, ``sortDesc``).
    """
    n_page, taille, tri, decroissant = get_pagination(request)
    taille = max(1, min(taille, TAILLE_MAX))
    filtres = _filtres(request.args)

    corps = {
        "q": request.args.get("q", "").strip(),
        "offset": (max(1, n_page) - 1) * taille,
        "limit": taille,
        "attributesToHighlight": ["texte"],
        "attributesToCrop": ["texte"],
        "cropLength": 45,
        "highlightPreTag": DEBUT_SURLIGNAGE,
        "highlightPostTag": FIN_SURLIGNAGE,
        "attributesToRetrieve": ["id", "ark", "annee", "type_publication", "titre_fascicule",
                                 "ordre_ocr", "numero_page_affiche", "numero_page_estime",
                                 "vue_gallica", "vue_exacte", "personnes", "lieux", "sujets",
                                 "siecles", "periodes"],
        "facets": FACETTES,
    }
    if filtres:
        corps["filter"] = " AND ".join(filtres)
    if tri in ("annee", "ordre_ocr"):
        corps["sort"] = [f"{tri}:{'desc' if decroissant else 'asc'}"]
    if request.args.get("strict", "").lower() in ("1", "true", "vrai"):
        # Par défaut Meilisearch élargit la recherche en abandonnant les derniers
        # mots de la requête : utile sur un texte océrisé, gênant pour une
        # recherche précise. « strict » exige la présence de tous les mots.
        corps["matchingStrategy"] = "all"

    try:
        reponse = meili.rechercher(meili.INDEX_PAGES, corps)
    except meili.MeiliIndisponible as exc:
        return json_result(False, f"Moteur de recherche indisponible : {exc}"), 503

    return json_result(
        True,
        resultats=[_resultat(page) for page in reponse.get("hits", [])],
        total=reponse.get("estimatedTotalHits", 0),
        facettes=reponse.get("facetDistribution", {}),
        duree_ms=reponse.get("processingTimeMs"),
    ), 200


@sat_biblio.route("/bulletins/fascicules/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def fascicules_bulletins():
    """Liste des fascicules indexés, avec leur nombre de pages."""
    try:
        reponse = meili.rechercher(meili.INDEX_PAGES, {
            "q": "", "limit": 1, "facets": ["ark", "annee", "type_publication"],
        })
    except meili.MeiliIndisponible as exc:
        return json_result(False, f"Moteur de recherche indisponible : {exc}"), 503

    distribution = reponse.get("facetDistribution", {})
    nb_pages_par_ark = distribution.get("ark", {})

    # La première page de chaque fascicule porte déjà toutes ses métadonnées :
    # une seule requête suffit, inutile d'en lancer une par fascicule.
    try:
        premieres = meili.rechercher(meili.INDEX_PAGES, {
            "q": "", "limit": max(1, len(nb_pages_par_ark)), "filter": "ordre_ocr = 1",
            "sort": ["annee:asc"],
            "attributesToRetrieve": ["ark", "annee", "type_publication", "titre_fascicule"],
        }).get("hits", [])
    except meili.MeiliIndisponible as exc:
        return json_result(False, f"Moteur de recherche indisponible : {exc}"), 503

    fascicules = [{**page, "nb_pages": nb_pages_par_ark.get(page.get("ark"), 0)}
                  for page in premieres]
    fascicules.sort(key=lambda f: (f.get("annee", 0), f.get("titre_fascicule", "")))

    return json_result(True, fascicules=fascicules,
                       annees=distribution.get("annee", {}),
                       types=distribution.get("type_publication", {})), 200


@sat_biblio.route("/bulletins/<ark>/pages/<int:ordre>/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def page_bulletin(ark, ordre):
    """Texte intégral d'une page, avec sa citation prête à l'emploi."""
    try:
        page = meili.document(meili.INDEX_PAGES, f"{ark}-{ordre:04d}")
    except meili.MeiliIndisponible as exc:
        return json_result(False, f"Moteur de recherche indisponible : {exc}"), 503
    if not page:
        return json_result(False, "Page inconnue."), 404

    nb_pages = page.get("nb_pages_fascicule") or 0
    return json_result(
        True,
        page={
            **_resultat(page),
            "texte": page.get("texte", ""),
            "annees_citees": page.get("annees_citees", []),
            "nb_pages_fascicule": nb_pages,
            "citation": citation(page),
            "precedente": ordre - 1 if ordre > 1 else None,
            "suivante": ordre + 1 if ordre < nb_pages else None,
        }), 200


@sat_biblio.route("/bulletins/suggestions/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def suggestions_bulletins():
    """Autocomplétion des personnes, lieux et sujets repérés dans le corpus."""
    corps = {
        "q": request.args.get("q", "").strip(),
        "limit": max(1, min(int(request.args.get("limit", "10")), 30)),
        "sort": ["frequence:desc"],
    }
    type_ = request.args.get("type", "").strip()
    if type_:
        corps["filter"] = f"type = {meili.echapper(type_)}"

    try:
        reponse = meili.rechercher(meili.INDEX_ENTITES, corps)
    except meili.MeiliIndisponible as exc:
        return json_result(False, f"Moteur de recherche indisponible : {exc}"), 503

    return json_result(True, suggestions=[
        {"libelle": e.get("libelle"), "type": e.get("type"), "frequence": e.get("frequence")}
        for e in reponse.get("hits", [])]), 200
