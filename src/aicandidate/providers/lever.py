BASE_URL = "https://api.lever.co/v0/postings"

import logging

logger = logging.getLogger(__name__)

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


def fetch_jobs(board_tokens, client):
    # Temporaire : garde les tests existants verts pendant le refactor
    return LeverProvider().fetch_jobs(board_tokens, client)
