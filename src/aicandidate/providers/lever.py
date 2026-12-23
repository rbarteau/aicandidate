BASE_URL = "https://api.lever.co/v0/postings"

import logging

logger = logging.getLogger(__name__)

from aicandidate.offres import Offre
from aicandidate.providers.base import Provider


class LeverProvider(Provider):
    nom = "lever"

    def url(self, entreprise: str) -> str:
        return f"{BASE_URL}/{entreprise}"

    def params(self) -> dict:
        """mode=json est explicite : le format par défaut de l'API n'est pas documenté."""
        return {"mode": "json"}

    def extraire_offres(self, data) -> list[dict]:
        """Lever renvoie directement la liste des offres, sans enveloppe."""
        return data

    def vers_offre(self, brute: dict, entreprise: str):
        return Offre(
            plateforme=self.nom,
            entreprise=entreprise,
            id=str(brute["id"]),
            titre=brute["text"],
            url=brute["hostedUrl"],
            lieux=[cat for cat in brute["categories"]["allLocations"]]
            if brute["categories"]["allLocations"]
            else [],
        )
