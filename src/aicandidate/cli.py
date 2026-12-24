"""Point d'entrée en ligne de commande d'AICandidate."""

import argparse
import logging
from pathlib import Path

import httpx

from aicandidate.collecte import collecter
from aicandidate.config import charger_entreprises
from aicandidate.offres import Offre

# 10 secondes pour se connecter, mais jusqu'à 90 secondes pour lire la réponse :
# certaines entreprises (Datadog...) mettent longtemps à préparer la liste
# complète de leurs offres avec leurs descriptions.
DELAI_HTTP = httpx.Timeout(10, read=90)

LONGUEUR_APERCU = 100


def formater_offre(offre: Offre) -> str:
    """Deux lignes lisibles pour afficher une offre dans le terminal."""
    if offre.date_derniere_publication is not None:
        date = offre.date_derniere_publication.date().isoformat()
    else:
        date = "date inconnue"

    lieux = ", ".join(offre.lieux) if offre.lieux else "lieu inconnu"

    # La description est sur plusieurs lignes : on l'aplatit pour l'aperçu
    apercu = " ".join(offre.description.split())
    if len(apercu) > LONGUEUR_APERCU:
        apercu = apercu[:LONGUEUR_APERCU] + "..."

    return f"{date} - {offre.entreprise} - {offre.titre} - {lieux} ({offre.url})\n    {apercu}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="aicandidate")
    sous_commandes = parser.add_subparsers(dest="commande", required=True)

    commande_collecter = sous_commandes.add_parser("collecter", help="Collecte les offres")
    commande_collecter.add_argument(
        "--config",
        type=Path,
        default=Path("config/entreprises.toml"),
        help="Fichier de configuration des entreprises",
    )

    arguments = parser.parse_args(argv)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s : %(message)s")

    if arguments.commande == "collecter":
        entreprises = charger_entreprises(arguments.config)
        with httpx.Client(timeout=DELAI_HTTP) as client:
            offres = collecter(entreprises, client=client)
        for offre in offres:
            print(formater_offre(offre))
        print(f"\nOffres collectées : {len(offres)} (entreprises interrogées : {len(entreprises)})")
