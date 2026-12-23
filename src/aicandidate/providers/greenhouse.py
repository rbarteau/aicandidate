BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

import logging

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

    def vers_offre(self, brute: dict, entreprise: str):

        location = brute.get("location") or {}
        nom = location.get("name")

        return Offre(
            plateforme=self.nom,
            entreprise=entreprise,
            id=str(brute["id"]),
            titre=brute["title"],
            url=brute["absolute_url"],
            lieux = [nom] if nom else [],
        )
