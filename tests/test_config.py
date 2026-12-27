import pytest
from pydantic import ValidationError

from aicandidate.config import charger_entreprises


@pytest.fixture
def ecrire_config(tmp_path):
    """Renvoie une fonction qui écrit un fichier de configuration temporaire et renvoie son chemin."""

    def _ecrire(contenu):
        fichier = tmp_path / "entreprises.toml"
        fichier.write_text(contenu, encoding="utf-8")
        return fichier

    return _ecrire


def test_charge_les_entreprises_d_un_fichier(ecrire_config):
    fichier = ecrire_config(
        """
        [[entreprises]]
        nom = "Doctolib"
        plateforme = "greenhouse"
        identifiant = "doctolib"
        conseil = true
        """
    )

    entreprises = charger_entreprises(fichier)

    assert len(entreprises) == 1
    assert entreprises[0].nom == "Doctolib"
    assert entreprises[0].plateforme == "greenhouse"
    assert entreprises[0].identifiant == "doctolib"
    assert entreprises[0].conseil is True


def test_une_plateforme_inconnue_leve_une_erreur(ecrire_config):
    fichier = ecrire_config(
        """
        [[entreprises]]
        nom = "Doctolib"
        plateforme = "inconnue"
        identifiant = "doctolib"
        """
    )

    with pytest.raises(ValidationError, match ="plateforme"):
        charger_entreprises(fichier)


def test_conseil_est_facultatif_et_vaut_false_par_defaut(ecrire_config):
    fichier = ecrire_config(
        """
        [[entreprises]]
        nom = "Doctolib"
        plateforme = "greenhouse"
        identifiant = "doctolib"
        """
    )

    entreprises = charger_entreprises(fichier)

    assert len(entreprises) == 1
    assert entreprises[0].conseil is False 


def test_une_cle_inconnue_est_refusee(ecrire_config):
    fichier = ecrire_config(
        """
        [[entreprises]]
        nom = "Doctolib"
        plateforme = "greenhouse"
        identifiant = "doctolib"
        fausse_cle = true
        """
    )

    with pytest.raises(ValidationError, match="fausse_cle"):
        charger_entreprises(fichier)


def test_un_fichier_sans_entreprise_donne_une_liste_vide(ecrire_config):
    fichier = ecrire_config(
        """
        # Un commentaire
        """,
    )

    entreprises = charger_entreprises(fichier)

    assert len(entreprises) == 0

