from datetime import UTC, datetime

import httpx
import pytest

from aicandidate.providers.lever import LeverProvider


# création des fixtures pour les tests
@pytest.fixture
def donnees_blablacar(charger_fixture):
    return charger_fixture("lever_blablacar.json")


def test_demande_les_offres_a_la_bonne_url():
    requetes_recues = []

    def faux_serveur(request):
        requetes_recues.append(request)
        return httpx.Response(200, json=[])

    client = httpx.Client(transport=httpx.MockTransport(faux_serveur))

    LeverProvider().fetch_jobs(["alpha"], client=client)

    assert len(requetes_recues) == 1
    requete = requetes_recues[0]
    assert requete.url.host == "api.lever.co"
    assert requete.url.path == "/v0/postings/alpha"
    assert requete.url.params["mode"] == "json"


def test_extrait_les_offres_d_une_vraie_reponse(donnees_blablacar, faux_client):
    client = faux_client({"blablacar": httpx.Response(200, json=donnees_blablacar)})

    offres = LeverProvider().fetch_jobs(["blablacar"], client=client)

    assert [offre["id"] for offre in offres] == [offre["id"] for offre in donnees_blablacar]


def test_convertit_une_offre_brute_en_offre(donnees_blablacar):
    brute = donnees_blablacar[0]

    offre = LeverProvider().vers_offre(brute, entreprise="blablacar")

    assert offre.plateforme == "lever"
    assert offre.entreprise == "blablacar"
    assert offre.id == str(brute["id"])
    assert offre.titre == brute["text"]
    assert offre.url == brute["hostedUrl"]
    assert offre.lieux == brute["categories"]["allLocations"]
    assert offre.date_derniere_publication == datetime(2026, 9, 17, 6, 35, 11, 138000, tzinfo=UTC)
    assert "<" not in offre.description
    assert "&lt;" not in offre.description
    assert (
        "We are looking for a Compensation & Benefits Specialist with 5+ years of hands-on "
        "experience to support, evolve and operate our global C&B programs." in offre.description
    )


def offre_lever_minimale(**champs):
    """Un exemple naïf d'offre brute Lever avec les champs obligatoires,
    complétée ou modifiée par les champs passés en argument, pour faciliter les tests"""
    brute = {"id": "a", "text": "Data Scientist", "hostedUrl": "https://exemple.com/1"}
    brute.update(champs)
    return brute


@pytest.mark.parametrize(
    "champs",
    [{}, {"categories": None}, {"categories": {"allLocations": []}}],
    ids=["sans_categories", "categories_null", "allLocations_vides"],
)
def test_une_offre_sans_lieu_a_une_liste_de_lieux_vide(champs):
    brute = offre_lever_minimale(**champs)

    offre = LeverProvider().vers_offre(brute, entreprise="alpha")

    assert offre.lieux == []


@pytest.mark.parametrize(
    "champs",
    [{}, {"createdAt": None}],
    ids=["sans_date", "date_nulle"],
)
def test_une_offre_sans_date_a_une_date_nulle(champs):
    brute = offre_lever_minimale(**champs)

    offre = LeverProvider().vers_offre(brute, entreprise="alpha")

    assert offre.date_derniere_publication is None


@pytest.mark.parametrize(
    "valeur",
    ["hier", 10**20],
    ids=["chaine", "nombre_absurde"],
)
def test_une_date_illisible_donne_une_date_nulle_et_un_avertissement(valeur, caplog):
    brute = offre_lever_minimale(createdAt=valeur)

    offre = LeverProvider().vers_offre(brute, entreprise="alpha")

    assert offre.date_derniere_publication is None

    avertissements = [r for r in caplog.records if r.levelname == "WARNING"]
    assert len(avertissements) == 1
    message = avertissements[0].getMessage()
    assert brute["id"] in message
    assert repr(valeur) in message


@pytest.mark.parametrize(
    "champs",
    [
        {},
        {"description": None, "lists": None, "additional": None},
    ],
    ids=["sans_contenu", "champs_nuls"],
)
def test_une_offre_sans_contenu_ne_fait_pas_planter_la_conversion(champs):
    brute = offre_lever_minimale(**champs)

    offre = LeverProvider().vers_offre(brute, entreprise="alpha")

    assert "<" not in offre.description


def test_une_section_sans_contenu_garde_son_titre():
    brute = offre_lever_minimale(lists=[{"text": "Your qualifications"}])

    offre = LeverProvider().vers_offre(brute, entreprise="alpha")

    assert offre.description == "Your qualifications"
