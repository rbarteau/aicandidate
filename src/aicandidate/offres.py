from pydantic import BaseModel


class Offre(BaseModel):
    """Une offre d'emploi, dans un format commun à toutes les plateformes."""

    plateforme: str
    entreprise: str
    id: str
    titre: str
    url: str
    lieux: list[str] = []
