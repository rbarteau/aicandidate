"""Le profil et les critères du candidat, lus dans un fichier privé, ignoré par Git."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class CriteresCandidat(BaseModel):
    """Un champ par critère du Verdict (sauf « autre », générique), dans l'ordre d'élimination."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type_poste: str = Field(min_length=1)
    lieu: str = Field(min_length=1)
    contrat: str = Field(min_length=1)
    experience: str = Field(min_length=1)
    profil: str = Field(min_length=1)


class Candidat(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    profil: str = Field(min_length=1)
    criteres: CriteresCandidat


def charger_candidat(chemin: str | Path) -> Candidat:
    """Lit et valide le fichier du candidat."""
    chemin = Path(chemin)
    if not chemin.exists():
        raise FileNotFoundError(
            f"Fichier candidat introuvable : {chemin}. "
            "Copiez config/candidat.exemple.toml vers ce chemin et remplissez-le."
        )
    with open(chemin, "rb") as fichier:
        return Candidat(**tomllib.load(fichier))
