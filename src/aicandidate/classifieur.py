import hashlib
import json
from abc import ABC, abstractmethod
from typing import Literal

from aicandidate.candidat import Candidat
from aicandidate.offres import Offre
from aicandidate.prompt import construire_systeme, formater_offre_pour_llm
from aicandidate.verdict import Verdict

MODELE_PAR_DEFAUT = "claude-haiku-5-5"
EFFORT_PAR_DEFAUT = "low"
MAX_TOKENS = 2000

Effort = Literal["low", "medium", "high"]


class ErreurClassement(Exception):
    """Exception levée lorsqu'une offre n'a pas pu être classée par le LLM."""


class Classifieur(ABC):
    """Classe abstraite qui définit l'interface d'un classifieur de candidatures."""

    modele: str
    empreinte: str
    # Tokens consommés depuis la création du classifieur, pour mesurer le coût
    tokens_entree: int = 0
    tokens_sortie: int = 0

    @abstractmethod
    def classer(self, offre: Offre) -> Verdict:
        """Renvoie le verdict du LLM sur une offre, en respectant le format de la classe Verdict."""


class ClassifieurClaude(Classifieur):
    """Implémentation du classifieur qui utilise l'API Claude."""

    def __init__(
        self,
        candidat: Candidat,
        client,
        modele=MODELE_PAR_DEFAUT,
        effort: Effort = EFFORT_PAR_DEFAUT,
    ):
        self.candidat = candidat
        self.client = client
        self.modele = modele
        self.prompt_systeme = construire_systeme(candidat)
        self.effort = effort
        self.empreinte = calculer_empreinte(
            self.prompt_systeme,
            modele,
            effort,
            json.dumps(Verdict.model_json_schema(), sort_keys=True),
        )

    def classer(self, offre: Offre) -> Verdict:
        reponse = self.client.messages.parse(
            model=self.modele,
            max_tokens=MAX_TOKENS,
            system=self.prompt_systeme,  # la partie fixe du prompt
            messages=[{"role": "user", "content": formater_offre_pour_llm(offre)}],  # l'offre
            output_format=Verdict,
            output_config={"effort": self.effort},  # effort de parsing : low, medium ou high
        )

        self.tokens_entree += reponse.usage.input_tokens
        self.tokens_sortie += reponse.usage.output_tokens

        if reponse.parsed_output is None:
            raise ErreurClassement(
                f"Réponse inutilisable pour l'offre {offre.id} (arrêt : {reponse.stop_reason})"
            )

        return reponse.parsed_output


def calculer_empreinte(*elements: str) -> str:
    """Un hachage court des éléments : il change dès que l'un d'eux change, même d'un caractère."""
    contenu = "\x00".join(elements)  # un séparateur qui ne peut pas apparaître dans le texte
    return hashlib.sha256(contenu.encode("utf-8")).hexdigest()[:12]
