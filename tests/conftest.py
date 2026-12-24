import json
from itertools import count
from pathlib import Path

import httpx
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


# Fonction de chargement des fixtures
@pytest.fixture
def charger_fixture():  # aucun paramètre pour pytest
    def _charger(nom):  # la fonction que le test va appeler
        return json.loads((FIXTURES / nom).read_text(encoding="utf-8"))

    return _charger  # on renvoie la fonction, sans l'appeler


@pytest.fixture
def faux_client():
    """Renvoie une fonction qui construit un client httpx dont le faux serveur répond,
    pour chaque identifiant d'entreprise, ce que prévoit le dictionnaire
    `reponse_par_entreprise` : une réponse, ou une exception à lever."""

    # La fixture ne peut pas recevoir le dictionnaire de réponses en paramètre :
    # elle renvoie donc une fonction, que le test appellera avec ce dictionnaire.
    def _construire(reponse_par_entreprise):
        def faux_serveur(request):
            # greenhouse : "/v1/boards/stripe/jobs" -> ["", "v1", "boards", "stripe", "jobs"]
            # lever      : "/v0/postings/blablacar" -> ["", "v0", "postings", "blablacar"]
            entreprise = request.url.path.split("/")[3]
            if entreprise not in reponse_par_entreprise:
                raise AssertionError(f"Requête inattendue : {request.url}")

            reponse = reponse_par_entreprise[entreprise]
            if isinstance(reponse, Exception):
                raise reponse  # simule une panne : délai dépassé, connexion impossible...
            return reponse

        return httpx.Client(transport=httpx.MockTransport(faux_serveur))

    return _construire


@pytest.fixture
def offre_greenhouse_minimale():
    """Renvoie une fonction qui fabrique une offre brute Greenhouse valide.
    Chaque offre fabriquée a un identifiant différent."""
    compteur = count(1)

    def _fabriquer(**champs):
        numero = next(compteur)
        brute = {
            "id": numero,
            "title": "Data Scientist",
            "absolute_url": f"https://exemple.com/{numero}",
        }
        brute.update(champs)
        return brute

    return _fabriquer


@pytest.fixture
def offre_lever_minimale():
    """Renvoie une fonction qui fabrique une offre brute Lever valide.
    Chaque offre fabriquée a un identifiant différent."""
    compteur = count(1)

    def _fabriquer(**champs):
        numero = next(compteur)
        brute = {
            "id": f"offre-{numero}",
            "text": "Data Scientist",
            "hostedUrl": f"https://exemple.com/{numero}",
        }
        brute.update(champs)
        return brute

    return _fabriquer
