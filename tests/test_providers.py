from collections import Counter

import httpx
import pytest

from aicandidate.providers.greenhouse import GreenhouseProvider
from aicandidate.providers.lever import LeverProvider


@pytest.fixture(params=["greenhouse", "lever"])
def plateforme(request):
    """Chaque test qui utilise cette fixture tourne une fois par provider.
    Renvoie le provider et une fonction qui emballe une liste d'offres
    au format de réponse de sa plateforme."""
    if request.param == "greenhouse":
        return GreenhouseProvider(), lambda offres: {"jobs": offres}
    return LeverProvider(), lambda offres: offres


def test_renvoie_les_offres_dune_entreprise(plateforme, faux_client):
    provider, emballer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([{"id": 1}, {"id": 2}])),
        }
    )

    offres = provider.fetch_jobs(["alpha"], client=client)

    assert len(offres) == 2


def test_renvoie_les_offres_de_plusieurs_entreprises(plateforme, faux_client):
    provider, emballer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([{"id": 1}, {"id": 2}])),
            "beta": httpx.Response(200, json=emballer([{"id": 3}])),
        }
    )

    offres = provider.fetch_jobs(["alpha", "beta"], client=client)

    assert len(offres) == 3


def test_chaque_offre_indique_de_quelle_entreprise_elle_vient(plateforme, faux_client):
    provider, emballer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([{"id": 1}, {"id": 2}])),
            "beta": httpx.Response(200, json=emballer([{"id": 3}])),
        }
    )

    offres = provider.fetch_jobs(["alpha", "beta"], client=client)

    assert Counter(offre["board_token"] for offre in offres) == {"alpha": 2, "beta": 1}


def test_une_entreprise_inexistante_est_ignoree(plateforme, faux_client, caplog):
    provider, emballer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([{"id": 1}, {"id": 2}])),
            "inexistante": httpx.Response(404),
            "gamma": httpx.Response(200, json=emballer([{"id": 3}])),
        }
    )

    # Act : on appelle la fonction testée
    offres = provider.fetch_jobs(["alpha", "inexistante", "gamma"], client=client)

    # Assert : on vérifie le résultat
    assert len(offres) == 3

    # Assert : un seul avertissement, qui mentionne l'entreprise fautive
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    assert "inexistante" in avertissements[0].getMessage()


@pytest.mark.parametrize("code", [429, 500, 503])
def test_signale_les_erreurs_serveur(plateforme, faux_client, code):
    # Toute erreur HTTP autre qu'un 404 doit lever une exception qui conserve
    # le code d'origine. Ce test tourne pour chaque code et chaque plateforme (6 cas).
    provider, _ = plateforme
    client = faux_client({"alpha": httpx.Response(code)})

    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        provider.fetch_jobs(["alpha"], client=client)

    assert exc_info.value.response.status_code == code


def test_une_entreprise_sans_offre_est_un_cas_normal(plateforme, faux_client, caplog):
    provider, emballer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([{"id": 1}, {"id": 2}])),
            "beta": httpx.Response(200, json=emballer([])),
            "gamma": httpx.Response(200, json=emballer([{"id": 3}])),
        }
    )

    # Act
    offres = provider.fetch_jobs(["alpha", "beta", "gamma"], client=client)

    # Assert : les offres des autres entreprises sont bien récupérées
    assert len(offres) == 3

    # Assert : aucun avertissement, puisque ce n'est pas une erreur
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert avertissements == []
