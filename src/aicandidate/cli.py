"""Point d'entrée en ligne de commande d'AICandidate."""

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from aicandidate.collecte import collecter
from aicandidate.config import charger_entreprises
from aicandidate.filtres import AGE_MAX_PAR_DEFAUT, filtrer_par_date
from aicandidate.offres import Offre
from aicandidate.stockage import enregistrer_offres, ouvrir_base

# 10 secondes pour se connecter, mais jusqu'à 90 secondes pour lire la réponse :
# certaines entreprises (Datadog...) mettent longtemps à préparer la liste
# complète de leurs offres avec leurs descriptions.
DELAI_HTTP = httpx.Timeout(10, read=90)


def formater_offre(offre: Offre) -> str:
    """Deux lignes lisibles pour afficher une offre dans le terminal."""
    if offre.date_derniere_publication is not None:
        date = offre.date_derniere_publication.date().isoformat()
    else:
        date = "date inconnue"

    lieux = ", ".join(offre.lieux) if offre.lieux else "lieu inconnu"

    return f"{date} - {offre.entreprise} - {offre.titre} - {lieux} ({offre.url})"


def main(argv: list[str] | None = None) -> None:
    # Sous Windows, une sortie redirigée vers un fichier utilise par défaut
    # l'encodage cp1252, incapable d'écrire certains caractères (émojis,
    # alphabets asiatiques...) présents dans les titres d'offres.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(prog="aicandidate")
    sous_commandes = parser.add_subparsers(dest="commande", required=True)

    commande_collecter = sous_commandes.add_parser("collecter", help="Collecte les offres")
    commande_collecter.add_argument(
        "--config",
        type=Path,
        default=Path("config/entreprises.toml"),
        help="Fichier de configuration des entreprises",
    )
    commande_collecter.add_argument(
        "--base",
        type=Path,
        default=Path("donnees/aicandidate.db"),
        help="Base de données des offres",
    )

    arguments = parser.parse_args(argv)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s : %(message)s")

    if arguments.commande == "collecter":
        maintenant = datetime.now(UTC)

        entreprises = charger_entreprises(arguments.config)
        with httpx.Client(timeout=DELAI_HTTP) as client:
            offres = collecter(entreprises, client=client)

        offres_recentes = filtrer_par_date(offres, maintenant=maintenant)

        for offre in offres_recentes:
            print(formater_offre(offre))
        print(f"\nOffres collectées : {len(offres)} (entreprises interrogées : {len(entreprises)})")
        print(f"Offres de moins de {AGE_MAX_PAR_DEFAUT.days} jours : {len(offres_recentes)}")
        connexion = ouvrir_base(arguments.base)

        nouvelles = enregistrer_offres(connexion, offres_recentes, maintenant=maintenant)
        connexion.close()
        print(f"Nouvelles offres : {nouvelles}")
