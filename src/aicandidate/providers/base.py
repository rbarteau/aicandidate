"""Logique commune à toutes les sources d'offres d'emploi."""

import logging
from abc import ABC, abstractmethod

import httpx
from pydantic import ValidationError

from aicandidate.offres import Offre

logger = logging.getLogger(__name__)


class Provider(ABC):
    """Collecte les offres d'une liste d'entreprises sur une plateforme.

    L'algorithme de collecte est écrit une seule fois, ici. Chaque sous-classe
    ne fournit que ce qui est propre à sa plateforme : l'URL, les paramètres
    de requête, et l'endroit où se trouvent les offres dans la réponse.
    """

    @property  # L'utilisation de property nous permet d'appeler `self.nom` au lieu de `self.nom()`, ce qui est plus naturel pour un attribut.
    @abstractmethod  # On définit une méthode abstraite qui oblige les sous-classes à définir un nom deplateforme
    def nom(self) -> str:
        """Le nom de la plateforme, utilisé dans les messages de log."""

    def fetch_jobs(self, entreprises: list[str], client: httpx.Client) -> list[Offre]:
        offres = []

        for entreprise in entreprises:
            try:
                response = client.get(self.url(entreprise), params=self.params())

                # Entreprise introuvable : on la signale et on passe à la suivante
                if response.status_code == 404:
                    logger.warning("Entreprise introuvable sur %s : %s", self.nom, entreprise)
                    continue

                # Toute autre erreur HTTP (tout code qui n'est pas un succès 2xx) lève une exception
                response.raise_for_status()

            # Panne réseau (délai dépassé, connexion impossible) ou erreur serveur :
            # on ignore cette entreprise, sans interrompre la collecte des autres
            except (httpx.TransportError, httpx.HTTPStatusError) as erreur:
                logger.warning("Entreprise ignorée sur %s : %s (%s)", self.nom, entreprise, erreur)
                continue

            for brute in self.extraire_offres(response.json()):
                try:
                    offres.append(self.vers_offre(brute, entreprise))
                except (KeyError, ValidationError) as erreur:
                    logger.warning("Offre écartée chez %s (%s) : %s", entreprise, self.nom, erreur)

        return offres

    @abstractmethod
    def url(self, entreprise: str) -> str:
        """L'URL qui liste les offres d'une entreprise."""

    @abstractmethod
    def params(self) -> dict:
        """Les paramètres de requête à ajouter à l'URL."""

    @abstractmethod
    def extraire_offres(self, data) -> list[dict]:
        """La liste des offres, extraite de la réponse JSON de l'API."""

    @abstractmethod
    def vers_offre(self, brute: dict, entreprise: str) -> Offre:
        """Convertit une offre brute en instance de la classe Offre."""
