import sqlite3
from datetime import UTC, datetime

import pytest

from aicandidate.stockage import (
    enregistrer_offres,
    enregistrer_verdict,
    lire_offres_pertinentes,
    lire_offres_sans_verdict,
    ouvrir_base,
)
from aicandidate.verdict import Verdict

MAINTENANT = datetime(2026, 12, 27, tzinfo=UTC)
PERTINENTE = Verdict(raison="Data scientist à Paris.", pertinente=True, critere=None)
HORS_LIEU = Verdict(raison="Poste à Londres.", pertinente=False, critere="lieu")


@pytest.fixture
def connexion():
    connexion = ouvrir_base(":memory:")
    yield connexion
    connexion.close()


def test_une_nouvelle_offre_est_sans_verdict(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    assert lire_offres_sans_verdict(connexion) == [offre]


def test_une_offre_jugee_n_est_plus_sans_verdict(connexion, fabriquer_offre):
    jugee, en_attente = fabriquer_offre(), fabriquer_offre()
    enregistrer_offres(connexion, [jugee, en_attente], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion, jugee, HORS_LIEU, modele="claude-haiku-5-5", maintenant=MAINTENANT
    )

    assert lire_offres_sans_verdict(connexion) == [en_attente]


def test_seules_les_offres_pertinentes_sont_relues_avec_leur_raison(connexion, fabriquer_offre):
    pertinente, ecartee, en_attente = fabriquer_offre(), fabriquer_offre(), fabriquer_offre()
    enregistrer_offres(connexion, [pertinente, ecartee, en_attente], maintenant=MAINTENANT)

    enregistrer_verdict(connexion, pertinente, PERTINENTE, modele="m", maintenant=MAINTENANT)
    enregistrer_verdict(connexion, ecartee, HORS_LIEU, modele="m", maintenant=MAINTENANT)

    assert lire_offres_pertinentes(connexion) == [(pertinente, "Data scientist à Paris.")]


def test_un_nouveau_verdict_remplace_l_ancien(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    enregistrer_verdict(connexion, offre, HORS_LIEU, modele="m", maintenant=MAINTENANT)
    enregistrer_verdict(connexion, offre, PERTINENTE, modele="m", maintenant=MAINTENANT)

    assert lire_offres_pertinentes(connexion) == [(offre, "Data scientist à Paris.")]


def test_une_offre_mise_a_jour_garde_son_verdict(connexion, fabriquer_offre):
    offre = fabriquer_offre(titre="Data Scientist")
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)
    enregistrer_verdict(connexion, offre, PERTINENTE, modele="m", maintenant=MAINTENANT)

    enregistrer_offres(
        connexion, [offre.model_copy(update={"titre": "Data Scientist (H/F)"})], MAINTENANT
    )

    assert lire_offres_sans_verdict(connexion) == []


def test_le_verdict_enregistre_toutes_ses_informations(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion, offre, HORS_LIEU, modele="claude-haiku-5-5", maintenant=MAINTENANT
    )

    ligne = connexion.execute(
        "SELECT pertinente, critere, raison, modele, date FROM verdicts"
    ).fetchone()
    assert ligne == (0, "lieu", "Poste à Londres.", "claude-haiku-5-5", MAINTENANT.isoformat())


def test_une_base_creee_avant_les_verdicts_est_completee(tmp_path, fabriquer_offre):
    # Une base qui n'a que la table des offres, comme celle créée avant cette version
    chemin = tmp_path / "ancienne.db"
    ancienne = sqlite3.connect(chemin)
    ancienne.execute("CREATE TABLE offres (plateforme TEXT, entreprise TEXT, id TEXT)")
    ancienne.close()

    connexion = ouvrir_base(chemin)
    tables = {nom for (nom,) in connexion.execute("SELECT name FROM sqlite_master")}
    connexion.close()

    assert "verdicts" in tables
