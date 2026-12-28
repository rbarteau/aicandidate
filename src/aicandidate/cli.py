"""Point d'entrée en ligne de commande d'AICandidate."""

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
from anthropic import Anthropic
from dotenv import load_dotenv

from aicandidate.candidat import charger_candidat
from aicandidate.classifieur import (
    EFFORT_PAR_DEFAUT,
    MODELE_PAR_DEFAUT,
    Classifieur,
    ClassifieurClaude,
)
from aicandidate.collecte import collecter
from aicandidate.config import charger_entreprises
from aicandidate.evaluation import charger_jeu, evaluer, pourcentage, rediger_rapport
from aicandidate.filtres import AGE_MAX_PAR_DEFAUT, filtrer_par_date
from aicandidate.offres import Offre
from aicandidate.stockage import enregistrer_offres, lire_offres_pertinentes, ouvrir_base
from aicandidate.tri import trier_offres

# 10 secondes pour se connecter, mais jusqu'à 90 secondes pour lire la réponse :
# certaines entreprises (Datadog...) mettent longtemps à préparer la liste
# complète de leurs offres avec leurs descriptions.
DELAI_HTTP = httpx.Timeout(10, read=90)

BASE_PAR_DEFAUT = Path("donnees/aicandidate.db")


def formater_offre(offre: Offre) -> str:
    """Une ligne lisible pour afficher une offre dans le terminal."""
    if offre.date_derniere_publication is not None:
        date = offre.date_derniere_publication.date().isoformat()
    else:
        date = "date inconnue"

    lieux = ", ".join(offre.lieux) if offre.lieux else "lieu inconnu"

    return f"{date} - {offre.entreprise} - {offre.titre} - {lieux} ({offre.url})"


def creer_classifieur(chemin_candidat: Path, modele: str, effort: str) -> Classifieur:
    """Le vrai classifieur, qui appelle Claude. Remplacé par un faux dans les tests."""
    load_dotenv()  # lit la clé ANTHROPIC_API_KEY dans le fichier .env
    candidat = charger_candidat(chemin_candidat)
    return ClassifieurClaude(candidat, client=Anthropic(), modele=modele, effort=effort)


def main(argv: list[str] | None = None) -> None:
    # Sous Windows, une sortie redirigée vers un fichier utilise par défaut
    # l'encodage cp1252, incapable d'écrire certains caractères (émojis,
    # alphabets asiatiques...) présents dans les titres d'offres.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    arguments = _analyser_arguments(argv)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s : %(message)s")
    # Nos propres messages de progression (niveau INFO) restent visibles
    logging.getLogger("aicandidate").setLevel(logging.INFO)

    if arguments.commande == "collecter":
        _collecter(arguments)
    elif arguments.commande == "trier":
        _trier(arguments)
    elif arguments.commande == "pertinentes":
        _afficher_pertinentes(arguments)
    elif arguments.commande == "evaluer":
        _evaluer(arguments)


def _analyser_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="aicandidate")
    sous_commandes = parser.add_subparsers(dest="commande", required=True)

    commande_collecter = sous_commandes.add_parser("collecter", help="Collecte les offres")
    commande_collecter.add_argument(
        "--config",
        type=Path,
        default=Path("config/entreprises.toml"),
        help="Fichier de configuration des entreprises",
    )

    commande_trier = sous_commandes.add_parser(
        "trier", help="Fait juger par le LLM les offres sans verdict à jour"
    )
    commande_trier.add_argument(
        "--limite", type=int, default=None, help="Nombre maximal d'offres à juger"
    )

    commande_pertinentes = sous_commandes.add_parser(
        "pertinentes", help="Affiche les offres jugées pertinentes"
    )

    commande_evaluer = sous_commandes.add_parser(
        "evaluer", help="Mesure la qualité du tri sur le jeu d'évaluation étiqueté"
    )
    commande_evaluer.add_argument(
        "--jeu",
        type=Path,
        default=Path("evaluation/jeu_evaluation.jsonl"),
        help="Jeu d'évaluation étiqueté",
    )
    commande_evaluer.add_argument(
        "--passages", type=int, default=3, help="Nombre de passages par offre"
    )
    commande_evaluer.add_argument(
        "--rapport",
        type=Path,
        default=Path("evaluation/resultats.md"),
        help="Fichier où écrire le rapport",
    )

    for commande in (commande_collecter, commande_trier, commande_pertinentes):
        commande.add_argument(
            "--base", type=Path, default=BASE_PAR_DEFAUT, help="Base de données des offres"
        )

    # Les commandes qui appellent le LLM partagent les mêmes réglages
    for commande in (commande_trier, commande_evaluer):
        commande.add_argument(
            "--candidat",
            type=Path,
            default=Path("config/candidat.toml"),
            help="Profil et critères du candidat",
        )
        commande.add_argument("--modele", default=MODELE_PAR_DEFAUT, help="Modèle à utiliser")
        commande.add_argument(
            "--effort",
            choices=["low", "medium", "high"],
            default=EFFORT_PAR_DEFAUT,
            help="Effort de réflexion du modèle",
        )

    return parser.parse_args(argv)


def _collecter(arguments: argparse.Namespace) -> None:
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


def _trier(arguments: argparse.Namespace) -> None:
    # Le classifieur est créé avant d'ouvrir la base : un fichier candidat absent ou invalide
    # arrête la commande avant toute autre opération
    classifieur = creer_classifieur(arguments.candidat, arguments.modele, arguments.effort)

    connexion = ouvrir_base(arguments.base)
    try:
        bilan = trier_offres(
            connexion,
            classifieur,
            maintenant=datetime.now(UTC),
            limite=arguments.limite,
        )
    finally:
        connexion.close()  # même si le tri s'arrête sur une erreur

    print(f"Offres jugées : {bilan.jugees} (pertinentes : {bilan.pertinentes})")
    print(f"Offres ignorées après une erreur : {bilan.erreurs}")
    print(f"Offres restant à juger : {bilan.restantes}")


def _afficher_pertinentes(arguments: argparse.Namespace) -> None:
    connexion = ouvrir_base(arguments.base)
    pertinentes = lire_offres_pertinentes(connexion)
    connexion.close()

    for offre, raison in pertinentes:
        print(formater_offre(offre))
        print(f"    {raison}")
    print(f"\nOffres pertinentes : {len(pertinentes)}")


def _evaluer(arguments: argparse.Namespace) -> None:
    exemples = charger_jeu(arguments.jeu)
    classifieur = creer_classifieur(arguments.candidat, arguments.modele, arguments.effort)

    evaluation = evaluer(
        exemples, classifieur, passages=arguments.passages, maintenant=datetime.now(UTC)
    )

    arguments.rapport.parent.mkdir(parents=True, exist_ok=True)
    arguments.rapport.write_text(rediger_rapport(evaluation), encoding="utf-8")

    majorite = evaluation.metriques_majoritaires
    print(f"Précision : {pourcentage(majorite.precision)}")
    print(f"Rappel : {pourcentage(majorite.rappel)}")
    print(f"Offres instables : {len(evaluation.instables)} sur {len(exemples)}")
    if (cout := evaluation.cout_dollars) is not None:
        print(f"Coût estimé : {cout:.3f} $")
    print(f"Rapport écrit dans {arguments.rapport}")
