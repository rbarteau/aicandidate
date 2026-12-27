import logging
from datetime import UTC, datetime

import pytest

from aicandidate.classifieur import Classifieur, ErreurClassement
from aicandidate.stockage import (
    enregistrer_offres,
    lire_offres_pertinentes,
    lire_offres_sans_verdict,
    ouvrir_base,
)
from aicandidate.verdict import Verdict
from aicandidate.tri import Bilan, trier_offres

MAINTENANT = datetime(2026, 12, 27, tzinfo=UTC)


class FauxClassifieur(Classifieur):
    """Juge pertinentes les offres dont le titre contient « Data », écarte les autres,
    et lève une ErreurClassement pour les titres listés dans `illisibles`."""

    def __init__(self, illisibles=()):
        self.illisibles = set(illisibles)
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
    bilan = trier_offres(base, FauxClassifieur(), modele="faux", maintenant=MAINTENANT)

    assert bilan == Bilan(jugees=3, pertinentes=2, erreurs=0, restantes=0)
    assert [offre.titre for offre, _ in lire_offres_pertinentes(base)] == [
        "Data Scientist",
        "Data Analyst",
    ]
    assert lire_offres_sans_verdict(base) == []


def test_ne_juge_jamais_deux_fois_la_meme_offre(base):
    trier_offres(base, FauxClassifieur(), modele="faux", maintenant=MAINTENANT)
    second = FauxClassifieur()

    bilan = trier_offres(base, second, modele="faux", maintenant=MAINTENANT)

    assert second.jugees == []
    assert bilan == Bilan()


def test_la_limite_borne_le_nombre_d_offres_jugees(base):
    classifieur = FauxClassifieur()

    bilan = trier_offres(base, classifieur, modele="faux", maintenant=MAINTENANT, limite=2)

    assert classifieur.jugees == ["Data Scientist", "Commercial"]
    assert bilan == Bilan(jugees=2, pertinentes=1, erreurs=0, restantes=1)


def test_un_tri_limite_reprend_ou_il_s_etait_arrete(base):
    trier_offres(base, FauxClassifieur(), modele="faux", maintenant=MAINTENANT, limite=2)
    suite = FauxClassifieur()

    trier_offres(base, suite, modele="faux", maintenant=MAINTENANT)

    assert suite.jugees == ["Data Analyst"]


def test_une_offre_illisible_est_ignoree_avec_un_avertissement(base, caplog):
    classifieur = FauxClassifieur(illisibles={"Commercial"})

    bilan = trier_offres(base, classifieur, modele="faux", maintenant=MAINTENANT)

    assert bilan == Bilan(jugees=2, pertinentes=2, erreurs=1, restantes=1)
    assert [offre.titre for offre in lire_offres_sans_verdict(base)] == ["Commercial"]
    assert "Offre ignorée" in caplog.text
    assert caplog.records[0].levelno == logging.WARNING


def test_une_autre_erreur_arrete_le_tri_sans_perdre_les_verdicts_deja_rendus(base):
    class ClassifieurEnPanne(FauxClassifieur):
        def classer(self, offre):
            if offre.titre == "Commercial":
                raise RuntimeError("crédit épuisé")
            return super().classer(offre)

    with pytest.raises(RuntimeError, match="crédit épuisé"):
        trier_offres(base, ClassifieurEnPanne(), modele="faux", maintenant=MAINTENANT)

    assert [offre.titre for offre, _ in lire_offres_pertinentes(base)] == ["Data Scientist"]
