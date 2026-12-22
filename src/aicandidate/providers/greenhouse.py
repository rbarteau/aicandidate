BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

import logging

logger = logging.getLogger(__name__)

from aicandidate.providers.base import Provider


class GreenhouseProvider(Provider):
    nom = "greenhouse"

    def url(self, entreprise: str) -> str:
        return f"{BASE_URL}/{entreprise}/jobs"

    def params(self) -> dict:
        return {"content": "true"}

    def extraire_offres(self, data) -> list[dict]:
        return data["jobs"]


def fetch_jobs(board_tokens, client):
    # Temporaire : garde les tests existants verts pendant le refactor
    return GreenhouseProvider().fetch_jobs(board_tokens, client)
