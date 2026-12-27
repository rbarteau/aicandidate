from typing import get_args

import pytest
from pydantic import ValidationError

from aicandidate.candidat import CriteresCandidat, charger_candidat
from aicandidate.verdict import Critere

CRITERES_VALIDES = """
[criteres]
type_poste = "Data scientist."
lieu = "Paris."
contrat = "CDI."
experience = "Au plus 5 ans."
profil = "Correspond au profil."
"""


@pytest.fixture
def ecrire_candidat(tmp_path):
    def _ecrire(contenu: str):
        chemin = tmp_path / "candidat.toml"
        chemin.write_text(contenu, encoding="utf-8")
        return chemin

    return _ecrire


def test_criteres_du_candidat_alignes_sur_le_verdict():
    # Chaque critère du Verdict, sauf « autre », doit être décrit par le candidat, dans le même ordre
    attendus = [critere for critere in get_args(Critere) if critere != "autre"]

    assert list(CriteresCandidat.model_fields) == attendus


def test_candidat_charge(ecrire_candidat):
    chemin = ecrire_candidat('profil = """\n  Data scientist, 3 ans.\n"""\n' + CRITERES_VALIDES)

    candidat = charger_candidat(chemin)

    assert candidat.profil == "Data scientist, 3 ans."
    assert candidat.criteres.lieu == "Paris."


def test_critere_manquant_refuse(ecrire_candidat):
    chemin = ecrire_candidat(
        'profil = "Un profil."\n' + CRITERES_VALIDES.replace('lieu = "Paris."\n', "")
    )

    with pytest.raises(ValidationError, match="lieu"):
        charger_candidat(chemin)


def test_critere_inconnu_refuse(ecrire_candidat):
    chemin = ecrire_candidat('profil = "Un profil."\n' + CRITERES_VALIDES + 'salaire = "50k"\n')

    with pytest.raises(ValidationError, match="salaire"):
        charger_candidat(chemin)


def test_profil_vide_refuse(ecrire_candidat):
    chemin = ecrire_candidat('profil = "   "\n' + CRITERES_VALIDES)

    with pytest.raises(ValidationError, match="profil"):
        charger_candidat(chemin)


def test_fichier_absent_donne_une_erreur_explicite(tmp_path):
    with pytest.raises(FileNotFoundError, match="candidat.exemple.toml"):
        charger_candidat(tmp_path / "absent.toml")


def test_exemple_du_depot_est_valide():
    # L'exemple commité doit toujours rester un fichier valide
    candidat = charger_candidat("config/candidat.exemple.toml")

    assert candidat.profil


def test_critere_vide_refuse(ecrire_candidat):
    chemin = ecrire_candidat(
        'profil = "Un profil."\n' + CRITERES_VALIDES.replace('"Paris."', '"   "')
    )

    with pytest.raises(ValidationError, match="lieu"):
        charger_candidat(chemin)
