"""Évaluation du tri sur le jeu de référence étiqueté à la main.

Chaque offre est jugée plusieurs fois : les LLM ne sont pas déterministes, et une offre dont
le verdict change d'un passage à l'autre est un cas ambigu qu'il faut connaître.
"""

import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from aicandidate.classifieur import Classifieur, ErreurClassement
from aicandidate.offres import Offre
from aicandidate.verdict import Critere, Verdict

logger = logging.getLogger(__name__)

# Prix en dollars par million de tokens (entrée, sortie), pour estimer le coût
PRIX_PAR_MILLION = {"claude-haiku-5-5": (0.10, 0.50)}


class Exemple(BaseModel):
    """Une offre du jeu d'évaluation, avec l'étiquette posée à la main."""

    model_config = ConfigDict(extra="forbid")

    cle: str
    entreprise: str
    conseil: bool
    titre: str
    lieux: list[str]
    date_publication: date | None
    url: str
    description: str
    pertinente: bool
    critere_bloquant: Critere | None

    def vers_offre(self) -> Offre:
        plateforme, entreprise, identifiant = self.cle.split(":", 2)
        return Offre(
            plateforme=plateforme,
            entreprise=entreprise,
            id=identifiant,
            titre=self.titre,
            url=self.url,
            lieux=self.lieux,
            date_derniere_publication=None,
            description=self.description,
        )


def charger_jeu(chemin: str | Path) -> list[Exemple]:
    with open(chemin, encoding="utf-8") as fichier:
        return [Exemple.model_validate_json(ligne) for ligne in fichier if ligne.strip()]


@dataclass
class Resultat:
    """Les verdicts d'une offre, un par passage ; None quand la réponse était illisible."""

    exemple: Exemple
    verdicts: list[Verdict | None]

    @property
    def valides(self) -> list[Verdict]:
        return [verdict for verdict in self.verdicts if verdict is not None]

    @property
    def pertinente(self) -> bool | None:
        """Le vote majoritaire. Une égalité profite à l'offre, comme le demande le prompt."""
        if not self.valides:
            return None
        pour = sum(verdict.pertinente for verdict in self.valides)
        return pour * 2 >= len(self.valides)

    @property
    def critere(self) -> Critere | None:
        """Le critère le plus souvent donné parmi les verdicts négatifs."""
        criteres = [verdict.critere for verdict in self.valides if not verdict.pertinente]
        return Counter(criteres).most_common(1)[0][0] if criteres else None

    @property
    def stable(self) -> bool:
        """Tous les passages ont répondu, et tous ont rendu le même verdict."""
        return None not in self.verdicts and len({v.pertinente for v in self.valides}) == 1


@dataclass
class Metriques:
    vrais_positifs: int = 0
    faux_positifs: int = 0
    faux_negatifs: int = 0
    vrais_negatifs: int = 0

    @property
    def precision(self) -> float | None:
        """Parmi les offres retenues, la part qui était vraiment pertinente."""
        retenues = self.vrais_positifs + self.faux_positifs
        return self.vrais_positifs / retenues if retenues else None

    @property
    def rappel(self) -> float | None:
        """Parmi les offres pertinentes, la part qui a été retenue."""
        pertinentes = self.vrais_positifs + self.faux_negatifs
        return self.vrais_positifs / pertinentes if pertinentes else None

    @property
    def exactitude(self) -> float | None:
        total = self.vrais_positifs + self.faux_positifs + self.faux_negatifs + self.vrais_negatifs
        return (self.vrais_positifs + self.vrais_negatifs) / total if total else None


def calculer_metriques(paires: list[tuple[bool, bool | None]]) -> Metriques:
    """Compte les accords et désaccords entre étiquettes et prédictions.

    Chaque paire est (étiquette, prédiction). Une prédiction absente est ignorée.
    """
    metriques = Metriques()
    for attendu, predit in paires:
        if predit is None:
            continue
        if attendu and predit:
            metriques.vrais_positifs += 1
        elif predit:
            metriques.faux_positifs += 1
        elif attendu:
            metriques.faux_negatifs += 1
        else:
            metriques.vrais_negatifs += 1
    return metriques


@dataclass
class Evaluation:
    resultats: list[Resultat]
    modele: str
    empreinte: str
    passages: int
    debut: datetime
    duree_secondes: float
    tokens_entree: int
    tokens_sortie: int
    notes: list[str] = field(default_factory=list)

    def metriques_du_passage(self, numero: int) -> Metriques:
        return calculer_metriques(
            [
                (r.exemple.pertinente, v.pertinente if (v := r.verdicts[numero]) else None)
                for r in self.resultats
            ]
        )

    @property
    def metriques_majoritaires(self) -> Metriques:
        return calculer_metriques([(r.exemple.pertinente, r.pertinente) for r in self.resultats])

    @property
    def instables(self) -> list[Resultat]:
        return [resultat for resultat in self.resultats if not resultat.stable]

    @property
    def vrais_negatifs(self) -> list[Resultat]:
        return [r for r in self.resultats if not r.exemple.pertinente and r.pertinente is False]

    @property
    def accord_critere(self) -> float | None:
        """Parmi les offres écartées à raison, la part écartée pour le bon critère."""
        negatifs = self.vrais_negatifs
        if not negatifs:
            return None
        return sum(r.critere == r.exemple.critere_bloquant for r in negatifs) / len(negatifs)

    @property
    def cout_dollars(self) -> float | None:
        if self.modele not in PRIX_PAR_MILLION:
            return None
        prix_entree, prix_sortie = PRIX_PAR_MILLION[self.modele]
        return (self.tokens_entree * prix_entree + self.tokens_sortie * prix_sortie) / 1_000_000


def evaluer(
    exemples: list[Exemple],
    classifieur: Classifieur,
    passages: int,
    maintenant: datetime,
) -> Evaluation:
    """Fait juger chaque exemple `passages` fois. Rien n'est enregistré dans la base."""
    tokens_entree, tokens_sortie = classifieur.tokens_entree, classifieur.tokens_sortie
    debut = time.perf_counter()
    resultats = [Resultat(exemple, []) for exemple in exemples]

    for passage in range(1, passages + 1):
        logger.info("Passage %d sur %d", passage, passages)
        for resultat in resultats:
            try:
                verdict = classifieur.classer(resultat.exemple.vers_offre())
            except ErreurClassement as erreur:
                logger.warning("Réponse illisible : %s", erreur)
                verdict = None
            resultat.verdicts.append(verdict)

    return Evaluation(
        resultats=resultats,
        modele=classifieur.modele,
        empreinte=classifieur.empreinte,
        passages=passages,
        debut=maintenant,
        duree_secondes=time.perf_counter() - debut,
        tokens_entree=classifieur.tokens_entree - tokens_entree,
        tokens_sortie=classifieur.tokens_sortie - tokens_sortie,
    )


def pourcentage(valeur: float | None) -> str:
    return "—" if valeur is None else f"{valeur:.0%}"


def _milliers(nombre: int) -> str:
    """12000 devient « 12 000 », à la française."""
    return f"{nombre:,}".replace(",", "\u202f")


def _verdicts_lisibles(resultat: Resultat) -> str:
    return " / ".join(
        "illisible"
        if verdict is None
        else ("pertinente" if verdict.pertinente else f"non ({verdict.critere})")
        for verdict in resultat.verdicts
    )


def _ligne_erreur(resultat: Resultat) -> str:
    raison = next(
        (v.raison for v in resultat.valides if v.pertinente == resultat.pertinente),
        "",
    )
    attendu = (
        "pertinente"
        if resultat.exemple.pertinente
        else f"non pertinente ({resultat.exemple.critere_bloquant})"
    )
    return (
        f"- **{resultat.exemple.titre}** ({resultat.exemple.entreprise}) : étiquette "
        f"{attendu} ; verdicts {_verdicts_lisibles(resultat)}.\n  Raison du LLM : {raison}"
    )


def rediger_rapport(evaluation: Evaluation) -> str:
    """Le rapport d'évaluation, en Markdown."""
    resultats = evaluation.resultats
    majorite = evaluation.metriques_majoritaires
    nombre_pertinentes = sum(r.exemple.pertinente for r in resultats)
    cout = evaluation.cout_dollars

    lignes = [
        "# Évaluation du tri des offres",
        "",
        f"- Date : {evaluation.debut.date().isoformat()}",
        f"- Modèle : `{evaluation.modele}` ; empreinte du prompt : `{evaluation.empreinte}`",
        (
            f"- Jeu d'évaluation : {len(resultats)} offres étiquetées à la main, "
            f"dont {nombre_pertinentes} pertinentes"
        ),
        f"- Passages : {evaluation.passages} par offre",
        f"- Durée : {evaluation.duree_secondes / 60:.1f} min ; tokens : "
        f"{_milliers(evaluation.tokens_entree)} en entrée, "
        f"{_milliers(evaluation.tokens_sortie)} en sortie"
        + (f" ; coût estimé : {cout:.3f} $" if cout is not None else ""),
        "",
        "## Résultats",
        "",
        "| | Précision | Rappel | Exactitude |",
        "|---|---|---|---|",
    ]
    for numero in range(evaluation.passages):
        metriques = evaluation.metriques_du_passage(numero)
        lignes.append(
            f"| Passage {numero + 1} | {pourcentage(metriques.precision)} "
            f"| {pourcentage(metriques.rappel)} | {pourcentage(metriques.exactitude)} |"
        )
    lignes += [
        (
            f"| **Vote majoritaire** | **{pourcentage(majorite.precision)}** "
            f"| **{pourcentage(majorite.rappel)}** | **{pourcentage(majorite.exactitude)}** |"
        ),
        "",
        "Matrice de confusion du vote majoritaire :",
        "",
        "| | Jugée pertinente | Jugée non pertinente |",
        "|---|---|---|",
        f"| **Étiquetée pertinente** | {majorite.vrais_positifs} | {majorite.faux_negatifs} |",
        f"| **Étiquetée non pertinente** | {majorite.faux_positifs} | {majorite.vrais_negatifs} |",
        "",
        (
            f"- **Stabilité** : {len(resultats) - len(evaluation.instables)} offres sur "
            f"{len(resultats)} reçoivent le même verdict à chaque passage."
        ),
        (
            f"- **Accord sur le critère** : {pourcentage(evaluation.accord_critere)} des offres "
            "écartées à raison le sont pour le même premier critère que l'étiquette."
        ),
        "",
    ]

    faux_negatifs = [r for r in resultats if r.exemple.pertinente and r.pertinente is False]
    faux_positifs = [r for r in resultats if not r.exemple.pertinente and r.pertinente]
    sections = [
        ("Offres pertinentes écartées (faux négatifs)", faux_negatifs),
        ("Offres retenues à tort (faux positifs)", faux_positifs),
        ("Offres au verdict instable", evaluation.instables),
    ]
    for titre, liste in sections:
        lignes += [f"## {titre}", ""]
        lignes += [_ligne_erreur(r) for r in liste] if liste else ["Aucune."]
        lignes.append("")

    lignes += [
        "## Limites",
        "",
        (
            "- Le jeu est volontairement enrichi en offres pertinentes et en cas difficiles : "
            "sur l'ensemble des offres collectées, les offres pertinentes sont bien plus rares."
        ),
        (
            "- Le prompt est ajusté en regardant les erreurs sur ce même jeu : les scores sont "
            "donc optimistes. Les corrections portent sur des principes, jamais sur des offres "
            "particulières, pour limiter ce surapprentissage."
        ),
        (
            f"- Avec {nombre_pertinentes} offres pertinentes, chacune pèse "
            f"{pourcentage(1 / nombre_pertinentes if nombre_pertinentes else None)} du rappel."
        ),
        "",
    ]
    return "\n".join(lignes)
