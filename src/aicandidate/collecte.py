from collections import defaultdict

import httpx

from aicandidate.config import Entreprise
from aicandidate.offres import Offre
from aicandidate.providers.greenhouse import GreenhouseProvider
from aicandidate.providers.lever import LeverProvider

PROVIDERS = {
    "greenhouse": GreenhouseProvider(),
    "lever": LeverProvider(),
}


def collecter(entreprises: list[Entreprise], client: httpx.Client) -> list[Offre]:
    """Collecte les offres de toutes les entreprises, en utilisant le bon provider pour chaque plateforme."""

    identifiants_par_plateforme = defaultdict(list)
    for entreprise in entreprises:
        identifiants_par_plateforme[entreprise.plateforme].append(entreprise.identifiant)

    offres = []
    for plateforme, identifiants in identifiants_par_plateforme.items():
        offres.extend(PROVIDERS[plateforme].fetch_jobs(identifiants, client=client))

    return offres
