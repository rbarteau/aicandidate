from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Critere = Literal["type_poste", "lieu", "contrat", "experience", "profil", "autre"]


class Verdict(BaseModel):
    """Le verdict du LLM sur une offre, avec le critère bloquant si elle n'est pas pertinente."""

    model_config = ConfigDict(extra="forbid")

    raison: str = Field(
        description="Une phrase courte, en français, qui explique pourquoi l'offre est pertinente ou non.",
    )
    pertinente: bool
    critere: Critere | None = Field(
        description="Premier critère qui élimine l'offre ; null si elle est pertinente",
    )

    @model_validator(mode="after")
    def verifier_coherence(self) -> Self:
        if self.pertinente and self.critere is not None:
            raise ValueError("Une offre pertinente ne peut pas avoir de critère")
        if not self.pertinente and self.critere is None:
            raise ValueError("Une offre non pertinente doit avoir un critère")
        return self
