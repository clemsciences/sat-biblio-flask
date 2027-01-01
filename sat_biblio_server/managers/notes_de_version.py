"""
Notes de version publiées sur GitHub, en texte simple pour la lettre d'information.

Même traitement que services/lettreInformation.js, qui les propose sur la page de la lettre.
"""
import datetime
import re
from zoneinfo import ZoneInfo

import requests

URL_VERSIONS = "https://api.github.com/repos/clemsciences/sat-biblio-flask/releases"


def telecharger_versions() -> list:
    reponse = requests.get(URL_VERSIONS, timeout=20)
    reponse.raise_for_status()
    return reponse.json()


def texte_simple(markdown: str) -> str:
    texte = (markdown or "").replace("\r\n", "\n")
    for motif, remplacement in ((r"<!--[\s\S]*?-->", ""),
                                (r"(?m)^#{1,6}\s+", ""),
                                (r"(?m)^(\s*)[-*+]\s+", r"\1• "),
                                (r"!?\[([^\]]+)\]\((https?:[^)\s]+)\)", r"\1 (\2)"),
                                (r"\*\*(.+?)\*\*", r"\1"),
                                (r"`([^`\n]+)`", r"\1")):
        texte = re.sub(motif, remplacement, texte)
    return texte.strip()


def _mois(date: str) -> str:
    instant = datetime.datetime.strptime(date, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    return f"{instant.astimezone(ZoneInfo('Europe/Paris')):%Y-%m}"


def notes_du_mois(versions: list, mois: str) -> str:
    """Les notes des versions publiées pendant le mois (« 2026-12 »), de la plus ancienne à la plus récente."""
    publiees = [v for v in versions if not v.get("draft") and not v.get("prerelease") and v.get("published_at")
                and _mois(v["published_at"]) == mois]
    return "\n\n".join(f"{v.get('name') or v['tag_name']}\n{texte_simple(v.get('body'))}".strip()
                       for v in sorted(publiees, key=lambda v: v["published_at"]))
