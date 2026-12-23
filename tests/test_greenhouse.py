from datetime import datetime
from pathlib import Path

import httpx
import pytest

from aicandidate.providers.greenhouse import GreenhouseProvider

FIXTURES = Path(__file__).parent / "fixtures"


# création des fixtures pour les tests
@pytest.fixture
def donnees_stripe(charger_fixture):
    return charger_fixture("greenhouse_stripe.json")


def test_demande_les_offres_a_la_bonne_url():
    requetes_recues = []

    def faux_serveur(request):
        requetes_recues.append(request)
        return httpx.Response(200, json={"jobs": []})

    client = httpx.Client(transport=httpx.MockTransport(faux_serveur))

    GreenhouseProvider().fetch_jobs(["alpha"], client=client)

    assert len(requetes_recues) == 1
    requete = requetes_recues[0]
    assert requete.url.params["content"] == "true"
    assert requete.url.host == "boards-api.greenhouse.io"
    assert requete.url.path == "/v1/boards/alpha/jobs"


def test_extrait_les_offres_d_une_vraie_reponse(donnees_stripe, faux_client):
    client = faux_client({"stripe": httpx.Response(200, json=donnees_stripe)})

    offres = GreenhouseProvider().fetch_jobs(["stripe"], client=client)

    assert [offre["id"] for offre in offres] == [offre["id"] for offre in donnees_stripe["jobs"]]


def test_convertit_une_offre_brute_en_offre(donnees_stripe):
    brute = donnees_stripe["jobs"][0]

    offre = GreenhouseProvider().vers_offre(brute, entreprise="stripe")

    assert offre.plateforme == "greenhouse"
    assert offre.entreprise == "stripe"
    assert offre.id == str(brute["id"])
    assert offre.titre == brute["title"]
    assert offre.url == brute["absolute_url"]
    assert offre.lieux == [brute["location"]["name"]]
    assert offre.date_derniere_publication == datetime.fromisoformat(brute["updated_at"])
    assert offre.date_derniere_publication.tzinfo is not None
    assert "<" not in offre.description
    assert "&lt;" not in offre.description
    assert (
        "Abuse Operations is the front-line incident response and remediation function "
        "handling active product abuse and fraud impacting Stripe and its merchants."
        in offre.description
    )


def offre_greenhouse_minimale(**champs):
    """Un exemple naïf d'offre brute Greenhouse avec les champs obligatoires,
    complétée ou modifiée par les champs passés en argument, pour faciliter les tests"""
    brute = {"id": 1, "title": "Data Scientist", "absolute_url": "https://exemple.com/1"}
    brute.update(champs)
    return brute


@pytest.mark.parametrize(
    "champs",
    [{}, {"location": None}, {"location": {"name": ""}}],
    ids=["sans_location", "location_nulle", "nom_vide"],
)
def test_une_offre_sans_lieu_a_une_liste_de_lieux_vide(champs):
    brute = offre_greenhouse_minimale(**champs)

    offre = GreenhouseProvider().vers_offre(brute, entreprise="alpha")

    assert offre.lieux == []


@pytest.mark.parametrize(
    "champs",
    [{}, {"updated_at": None}, {"updated_at": ""}],
    ids=["sans_date", "date_nulle", "date_vide"],
)
def test_une_offre_sans_date_a_une_date_nulle(champs):
    brute = offre_greenhouse_minimale(**champs)

    offre = GreenhouseProvider().vers_offre(brute, entreprise="alpha")

    assert offre.date_derniere_publication is None


@pytest.mark.parametrize(
    "valeur",
    ["hier", "2026-13-45"],
    ids=["texte", "date_impossible"],
)
def test_une_date_illisible_donne_une_date_nulle_et_un_avertissement(valeur, caplog):
    brute = offre_greenhouse_minimale(updated_at=valeur)

    offre = GreenhouseProvider().vers_offre(brute, entreprise="alpha")

    assert offre.date_derniere_publication is None

    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    message = avertissements[0].getMessage()
    assert str(brute["id"]) in message
    assert repr(valeur) in message


@pytest.mark.parametrize(
    "champs",
    [{}, {"content": None}, {"content": ""}],
    ids=["sans_contenu", "contenu_nul", "contenu_vide"],
)
def test_une_offre_sans_contenu_a_une_description_vide(champs):
    brute = offre_greenhouse_minimale(**champs)

    offre = GreenhouseProvider().vers_offre(brute, entreprise="alpha")

    assert offre.description == ""
