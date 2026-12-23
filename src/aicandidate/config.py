import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Entreprise(BaseModel):
    """Une entreprise à surveiller, telle que décrite dans le fichier de configuration."""

    model_config = ConfigDict(extra="forbid")

    nom: str
    plateforme: Literal["greenhouse", "lever"]
    identifiant: str
    conseil: bool = False


def charger_entreprises(chemin: Path) -> list[Entreprise]:
    """Lit le fichier de configuration et renvoie la liste des entreprises à surveiller."""
    with open(chemin, "rb") as fichier:
        donnees = tomllib.load(fichier)

    return [Entreprise(**entreprise) for entreprise in donnees.get("entreprises", [])]
