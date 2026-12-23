from datetime import datetime

from pydantic import BaseModel, Field


class Offre(BaseModel):
    """Une offre d'emploi, dans un format commun à toutes les plateformes."""

    plateforme: str
    entreprise: str
    id: str
    titre: str
    url: str
    lieux: list[str] = []
    date_derniere_publication: datetime | None = Field(
        default=None,
        description="Date la plus récente indiquant que l'offre est active : "
        "Date de dernière mise à jour de l'offre chez Greenhouse et Date de création chez Lever.",
    )
    description: str
