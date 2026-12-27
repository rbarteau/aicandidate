import pytest
from pydantic import ValidationError

from aicandidate.verdict import Verdict


@pytest.mark.parametrize(
    ("pertinente", "critere"),
    [(True, None), (False, "lieu")],
    ids=["pertinente_sans_critere", "non_pertinente_avec_critere"],
)
def test_verdict_coherent_accepte(pertinente, critere):
    verdict = Verdict(raison="Une raison.", pertinente=pertinente, critere=critere)

    assert verdict.pertinente is pertinente
    assert verdict.critere == critere


def test_offre_pertinente_avec_critere_refusee():
    with pytest.raises(ValidationError, match="pertinente ne peut pas avoir de critère"):
        Verdict(raison="Une raison.", pertinente=True, critere="lieu")


def test_offre_non_pertinente_sans_critere_refusee():
    with pytest.raises(ValidationError, match="non pertinente doit avoir un critère"):
        Verdict(raison="Une raison.", pertinente=False, critere=None)


def test_critere_inconnu_refuse():
    with pytest.raises(ValidationError, match="critere"):
        Verdict(raison="Une raison.", pertinente=False, critere="salaire")


@pytest.mark.parametrize("champ_manquant", ["raison", "pertinente", "critere"])
def test_chaque_champ_est_obligatoire(champ_manquant):
    champs = {"raison": "Une raison.", "pertinente": True, "critere": None}
    del champs[champ_manquant]

    with pytest.raises(ValidationError, match=champ_manquant):
        Verdict(**champs)
