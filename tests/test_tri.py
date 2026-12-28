import logging
from datetime import UTC, datetime

import pytest

from aicandidate.classifieur import Classifieur, ErreurClassement
from aicandidate.stockage import (
    enregistrer_offres,
    lire_offres_a_juger,
    lire_offres_pertinentes,
    ouvrir_base,
)
from aicandidate.tri import Bilan, trier_offres
from aicandidate.verdict import Verdict

MAINTENANT = datetime(2026, 12, 27, tzinfo=UTC)
EMPREINTE = "v1"


class FauxClassifieur(Classifieur):
    """Juge pertinentes les offres dont le titre contient « Data », écarte les autres,
    et lève une ErreurClassement pour les titres listés dans `illisibles`."""

    modele = "faux-modele"

    def __init__(self, illisibles=(), empreinte=EMPREINTE):
        self.illisibles = set(illisibles)
        self.empreinte = empreinte
        self.jugees = []

    def classer(self, offre):
        self.jugees.append(offre.titre)
        if offre.titre in self.illisibles:
            raise ErreurClassement(f"Réponse inutilisable pour l'offre {offre.id}")
        if "Data" in offre.titre:
            return Verdict(raison="Poste data.", pertinente=True, critere=None)
        return Verdict(raison="Autre métier.", pertinente=False, critere="type_poste")


@pytest.fixture
def base(fabriquer_offre):
    """Une base avec trois offres : deux postes data et un poste commercial."""
    connexion = ouvrir_base(":memory:")
    offres = [
        fabriquer_offre(titre="Data Scientist"),
        fabriquer_offre(titre="Commercial"),
        fabriquer_offre(titre="Data Analyst"),
    ]
    enregistrer_offres(connexion, offres, maintenant=MAINTENANT)
    yield connexion
    connexion.close()


def test_juge_et_enregistre_toutes_les_offres(base):
    bilan = trier_offres(base, FauxClassifieur(), maintenant=MAINTENANT)

    assert bilan == Bilan(jugees=3, pertinentes=2, erreurs=0, restantes=0)
    assert [offre.titre for offre, _ in lire_offres_pertinentes(base)] == [
        "Data Scientist",
        "Data Analyst",
    ]
    assert lire_offres_a_juger(base, EMPREINTE) == []


def test_ne_juge_jamais_deux_fois_la_meme_offre(base):
    trier_offres(base, FauxClassifieur(), maintenant=MAINTENANT)
    second = FauxClassifieur()

    bilan = trier_offres(base, second, maintenant=MAINTENANT)

    assert second.jugees == []
    assert bilan == Bilan()


def test_la_limite_borne_le_nombre_d_offres_jugees(base):
    classifieur = FauxClassifieur()

    bilan = trier_offres(base, classifieur, maintenant=MAINTENANT, limite=2)

    assert classifieur.jugees == ["Data Scientist", "Commercial"]
    assert bilan == Bilan(jugees=2, pertinentes=1, erreurs=0, restantes=1)


def test_un_tri_limite_reprend_ou_il_s_etait_arrete(base):
    trier_offres(base, FauxClassifieur(), maintenant=MAINTENANT, limite=2)
    suite = FauxClassifieur()

    trier_offres(base, suite, maintenant=MAINTENANT)

    assert suite.jugees == ["Data Analyst"]


def test_une_offre_illisible_est_ignoree_avec_un_avertissement(base, caplog):
    classifieur = FauxClassifieur(illisibles={"Commercial"})

    bilan = trier_offres(base, classifieur, maintenant=MAINTENANT)

    assert bilan == Bilan(jugees=2, pertinentes=2, erreurs=1, restantes=1)
    assert [offre.titre for offre in lire_offres_a_juger(base, EMPREINTE)] == ["Commercial"]
    assert "Offre ignorée" in caplog.text
    assert caplog.records[0].levelno == logging.WARNING


def test_une_autre_erreur_arrete_le_tri_sans_perdre_les_verdicts_deja_rendus(base):
    class ClassifieurEnPanne(FauxClassifieur):
        def classer(self, offre):
            if offre.titre == "Commercial":
                raise RuntimeError("crédit épuisé")
            return super().classer(offre)

    with pytest.raises(RuntimeError, match="crédit épuisé"):
        trier_offres(base, ClassifieurEnPanne(), maintenant=MAINTENANT)

    assert [offre.titre for offre, _ in lire_offres_pertinentes(base)] == ["Data Scientist"]


def test_un_changement_d_empreinte_fait_rejuger_toutes_les_offres(base):
    trier_offres(base, FauxClassifieur(empreinte="v1"), maintenant=MAINTENANT)
    nouveau_prompt = FauxClassifieur(empreinte="v2")

    bilan = trier_offres(base, nouveau_prompt, maintenant=MAINTENANT)

    assert nouveau_prompt.jugees == ["Data Scientist", "Commercial", "Data Analyst"]
    assert bilan.jugees == 3
    assert lire_offres_a_juger(base, "v2") == []


def test_le_verdict_enregistre_le_modele_et_l_empreinte_du_classifieur(base):
    trier_offres(base, FauxClassifieur(empreinte="v1"), maintenant=MAINTENANT, limite=1)

    assert base.execute("SELECT modele, empreinte FROM verdicts").fetchall() == [
        ("faux-modele", "v1")
    ]
