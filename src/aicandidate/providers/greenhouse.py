BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

import html
import logging
from datetime import datetime

from aicandidate.texte import html_vers_texte

logger = logging.getLogger(__name__)

from aicandidate.offres import Offre
from aicandidate.providers.base import Provider


class GreenhouseProvider(Provider):
    nom = "greenhouse"

    def url(self, entreprise: str) -> str:
        return f"{BASE_URL}/{entreprise}/jobs"

    def params(self) -> dict:
        return {"content": "true"}

    def extraire_offres(self, data) -> list[dict]:
        return data["jobs"]

    def vers_offre(self, brute: dict, entreprise: str) -> Offre:

        location = brute.get("location") or {}
        nom_lieu = location.get("name")
        updated_at = brute.get("updated_at")
        date = None

        if updated_at:
            try:
                date = datetime.fromisoformat(updated_at)
            except ValueError:
                logger.warning("Date illisible pour l'offre %s : %r", brute["id"], updated_at)

        contenu = brute.get("content") or ""
        description = html_vers_texte(html.unescape(contenu))

        return Offre(
            plateforme=self.nom,
            entreprise=entreprise,
            id=str(brute["id"]),
            titre=brute["title"],
            url=brute["absolute_url"],
            lieux=[nom_lieu] if nom_lieu else [],
            date_derniere_publication=date,
            description=description,
        )
