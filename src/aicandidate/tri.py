"""Le tri des offres par le LLM : chaque offre sans verdict est jugée puis enregistrée."""

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime

from aicandidate.classifieur import Classifieur, ErreurClassement
from aicandidate.stockage import enregistrer_verdict, lire_offres_a_juger

logger = logging.getLogger(__name__)

FREQUENCE_PROGRESSION = 50


@dataclass
class Bilan:
    jugees: int = 0
    pertinentes: int = 0
    erreurs: int = 0
    restantes: int = 0


def trier_offres(
    connexion: sqlite3.Connection,
    classifieur: Classifieur,
    maintenant: datetime,
    limite: int | None = None,
) -> Bilan:
    """Fait juger les offres sans verdict à jour, au plus `limite` d'entre elles.

    Un verdict est à jour s'il porte l'empreinte actuelle du classifieur : modifier le profil,
    les critères, le prompt, le modèle ou l'effort périme tous les verdicts. Chaque verdict est enregistré dès qu'il est rendu : relancer le tri reprend là où il
    s'était arrêté. Une offre illisible est ignorée et sera retentée au prochain tri. Les
    autres erreurs (clé invalide, crédit épuisé, réseau) arrêtent le tri.
    """
    offres = lire_offres_a_juger(connexion, classifieur.empreinte)
    a_juger = offres if limite is None else offres[:limite]
    bilan = Bilan(restantes=len(offres) - len(a_juger))

    for numero, offre in enumerate(a_juger, start=1):
        try:
            verdict = classifieur.classer(offre)
        except ErreurClassement as erreur:
            logger.warning("Offre ignorée : %s", erreur)
            bilan.erreurs += 1
            continue

        enregistrer_verdict(
            connexion, offre, verdict, classifieur.modele, classifieur.empreinte, maintenant
        )
        bilan.jugees += 1
        bilan.pertinentes += verdict.pertinente

        if numero % FREQUENCE_PROGRESSION == 0:
            logger.info("%d offres sur %d traitées", numero, len(a_juger))

    bilan.restantes += bilan.erreurs
    return bilan
