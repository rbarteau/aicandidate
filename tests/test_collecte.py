import httpx

from aicandidate.collecte import collecter
from aicandidate.config import Entreprise


def test_collecte_les_offres_des_deux_plateformes(
    faux_client, offre_greenhouse_minimale, offre_lever_minimale
):
    entreprises = [
        Entreprise(nom="Alpha", plateforme="greenhouse", identifiant="alpha"),
        Entreprise(nom="Beta", plateforme="lever", identifiant="beta"),
        Entreprise(nom="Gamma", plateforme="greenhouse", identifiant="gamma"),
    ]
    client = faux_client(
        {
            "alpha": httpx.Response(200, json={"jobs": [offre_greenhouse_minimale()]}),
            "beta": httpx.Response(200, json=[offre_lever_minimale(), offre_lever_minimale()]),
            "gamma": httpx.Response(200, json={"jobs": [offre_greenhouse_minimale()]}),
        }
    )

    offres = collecter(entreprises, client=client)

    assert sorted(offre.entreprise for offre in offres) == ["alpha", "beta", "beta", "gamma"]

