from collections import Counter

import httpx
import pytest

from aicandidate.offres import Offre
from aicandidate.providers.greenhouse import GreenhouseProvider
from aicandidate.providers.lever import LeverProvider


@pytest.fixture(params=["greenhouse", "lever"])
def plateforme(request, offre_greenhouse_minimale, offre_lever_minimale):
    """Chaque test qui utilise cette fixture tourne une fois par provider.
    Renvoie le provider, une fonction qui emballe une liste d'offres au format
    de réponse de sa plateforme, et une fonction qui fabrique une offre brute valide."""
    if request.param == "greenhouse":
        return GreenhouseProvider(), lambda offres: {"jobs": offres}, offre_greenhouse_minimale
    return LeverProvider(), lambda offres: offres, offre_lever_minimale


def test_renvoie_les_offres_de_plusieurs_entreprises(plateforme, faux_client):
    provider, emballer, fabriquer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([fabriquer(), fabriquer()])),
            "beta": httpx.Response(200, json=emballer([fabriquer()])),
        }
    )

    offres = provider.fetch_jobs(["alpha", "beta"], client=client)

    assert len(offres) == 3


def test_chaque_offre_indique_de_quelle_entreprise_elle_vient(plateforme, faux_client):
    provider, emballer, fabriquer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([fabriquer(), fabriquer()])),
            "beta": httpx.Response(200, json=emballer([fabriquer()])),
        }
    )

    offres = provider.fetch_jobs(["alpha", "beta"], client=client)

    assert Counter(offre.entreprise for offre in offres) == {"alpha": 2, "beta": 1}


def test_une_entreprise_inexistante_est_ignoree(plateforme, faux_client, caplog):
    provider, emballer, fabriquer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([fabriquer(), fabriquer()])),
            "inexistante": httpx.Response(404),
            "gamma": httpx.Response(200, json=emballer([fabriquer()])),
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
def test_une_entreprise_en_erreur_serveur_est_ignoree(plateforme, faux_client, caplog, code):
    # Une erreur HTTP autre qu'un 404 chez une entreprise ne doit pas interrompre
    # la collecte : l'entreprise est ignorée, avec un avertissement qui donne le code.
    # Ce test tourne pour chaque code et chaque plateforme (6 cas).
    provider, emballer, fabriquer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([fabriquer()])),
            "en_erreur": httpx.Response(code),
            "gamma": httpx.Response(200, json=emballer([fabriquer()])),
        }
    )

    offres = provider.fetch_jobs(["alpha", "en_erreur", "gamma"], client=client)

    # Les offres des autres entreprises sont bien collectées
    assert len(offres) == 2

    # Un avertissement nomme l'entreprise et conserve le code d'erreur
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    message = avertissements[0].getMessage()
    assert "en_erreur" in message
    assert str(code) in message


def test_une_entreprise_sans_offre_est_un_cas_normal(plateforme, faux_client, caplog):
    provider, emballer, fabriquer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([fabriquer(), fabriquer()])),
            "beta": httpx.Response(200, json=emballer([])),
            "gamma": httpx.Response(200, json=emballer([fabriquer()])),
        }
    )

    # Act
    offres = provider.fetch_jobs(["alpha", "beta", "gamma"], client=client)

    # Assert : les offres des autres entreprises sont bien récupérées
    assert len(offres) == 3

    # Assert : aucun avertissement, puisque ce n'est pas une erreur
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert avertissements == []


def test_renvoie_des_objets_offre(plateforme, faux_client):
    provider, emballer, fabriquer = plateforme
    client = faux_client({"alpha": httpx.Response(200, json=emballer([fabriquer()]))})

    offres = provider.fetch_jobs(["alpha"], client=client)

    assert all(isinstance(offre, Offre) for offre in offres)


def test_une_offre_invalide_est_ecartee_avec_un_avertissement(plateforme, faux_client, caplog):
    provider, emballer, fabriquer = plateforme
    invalide = fabriquer()
    del invalide["id"]
    client = faux_client(
        {"alpha": httpx.Response(200, json=emballer([fabriquer(), invalide, fabriquer()]))}
    )

    offres = provider.fetch_jobs(["alpha"], client=client)

    # Les offres valides sont conservées, l'invalide est écartée
    assert len(offres) == 2

    # Un avertissement signale l'offre écartée, avec son entreprise
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    assert "alpha" in avertissements[0].getMessage()


def test_une_entreprise_qui_ne_repond_pas_est_ignoree(plateforme, faux_client, caplog):
    provider, emballer, fabriquer = plateforme
    client = faux_client(
        {
            "alpha": httpx.Response(200, json=emballer([fabriquer()])),
            "lente": httpx.ReadTimeout("délai dépassé"),
            "gamma": httpx.Response(200, json=emballer([fabriquer()])),
        }
    )

    offres = provider.fetch_jobs(["alpha", "lente", "gamma"], client=client)

    assert len(offres) == 2
    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    assert "lente" in avertissements[0].getMessage()
