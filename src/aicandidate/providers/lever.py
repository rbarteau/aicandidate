BASE_URL = "https://api.lever.co/v0/postings"

import html
import logging
from datetime import UTC, datetime

logger = logging.getLogger(__name__)

from aicandidate.offres import Offre
from aicandidate.providers.base import Provider
from aicandidate.texte import html_vers_texte


class LeverProvider(Provider):
    nom = "lever"

    def url(self, entreprise: str) -> str:
        return f"{BASE_URL}/{entreprise}"

    def params(self) -> dict:
        """mode=json est explicite : le format par défaut de l'API n'est pas documenté."""
        return {"mode": "json"}

    def extraire_offres(self, data) -> list[dict]:
        """Lever renvoie directement la liste des offres, sans enveloppe."""
        return data

    def vers_offre(self, brute: dict, entreprise: str) -> Offre:
        # Les lieux sont dans "categories" : on prend allLocations,
        # et à défaut le lieu principal, s'il existe
        categories = brute.get("categories") or {}
        lieu_principal = categories.get("location")
        lieux = categories.get("allLocations") or ([lieu_principal] if lieu_principal else [])
        # createdAt est en millisecondes depuis le 1er janvier 1970 (UTC)
        created_at = brute.get("createdAt")
        date = None
        if created_at is not None:
            try:
                date = datetime.fromtimestamp(created_at / 1000, tz=UTC)
            except (TypeError, ValueError, OverflowError, OSError):
                logger.warning("Date illisible pour l'offre %s : %r", brute["id"], created_at)
        # Les versions "Plain" de Lever sont parfois incomplètes :
        # on reconstruit la description à partir du HTML.
        morceaux = [brute.get("description") or ""]
        for section in brute.get("lists") or []:
            titre_section = html.escape(section.get("text") or "")
            morceaux.append(f"<h3>{titre_section}</h3>")
            morceaux.append(section.get("content") or "")
        morceaux.append(brute.get("additional") or "")
        description = html_vers_texte("".join(morceaux))

        return Offre(
            plateforme=self.nom,
            entreprise=entreprise,
            id=brute["id"],
            titre=brute["text"],
            url=brute["hostedUrl"],
            lieux=lieux,
            date_derniere_publication=date,
            description=description,
        )
