import sqlite3
from datetime import UTC, datetime

import pytest

from aicandidate.stockage import (
    enregistrer_offres,
    enregistrer_verdict,
    lire_offres_a_juger,
    lire_offres_pertinentes,
    ouvrir_base,
)
from aicandidate.verdict import Verdict

MAINTENANT = datetime(2026, 12, 27, tzinfo=UTC)
PERTINENTE = Verdict(raison="Data scientist à Paris.", pertinente=True, critere=None)
HORS_LIEU = Verdict(raison="Poste à Londres.", pertinente=False, critere="lieu")
EMPREINTE = "a1b2c3d4e5f6"


@pytest.fixture
def connexion():
    connexion = ouvrir_base(":memory:")
    yield connexion
    connexion.close()


def test_une_nouvelle_offre_est_a_juger(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    assert lire_offres_a_juger(connexion, EMPREINTE) == [offre]


def test_une_offre_jugee_avec_la_meme_empreinte_n_est_plus_a_juger(connexion, fabriquer_offre):
    jugee, en_attente = fabriquer_offre(), fabriquer_offre()
    enregistrer_offres(connexion, [jugee, en_attente], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion,
        jugee,
        HORS_LIEU,
        modele="claude-haiku-5-5",
        empreinte=EMPREINTE,
        maintenant=MAINTENANT,
    )

    assert lire_offres_a_juger(connexion, EMPREINTE) == [en_attente]


def test_seules_les_offres_pertinentes_sont_relues_avec_leur_raison(connexion, fabriquer_offre):
    pertinente, ecartee, en_attente = fabriquer_offre(), fabriquer_offre(), fabriquer_offre()
    enregistrer_offres(connexion, [pertinente, ecartee, en_attente], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion, pertinente, PERTINENTE, modele="m", empreinte=EMPREINTE, maintenant=MAINTENANT
    )
    enregistrer_verdict(
        connexion, ecartee, HORS_LIEU, modele="m", empreinte=EMPREINTE, maintenant=MAINTENANT
    )

    assert lire_offres_pertinentes(connexion) == [(pertinente, "Data scientist à Paris.")]


def test_un_nouveau_verdict_remplace_l_ancien(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion, offre, HORS_LIEU, modele="m", empreinte=EMPREINTE, maintenant=MAINTENANT
    )
    enregistrer_verdict(
        connexion, offre, PERTINENTE, modele="m", empreinte=EMPREINTE, maintenant=MAINTENANT
    )

    assert lire_offres_pertinentes(connexion) == [(offre, "Data scientist à Paris.")]


def test_une_offre_mise_a_jour_garde_son_verdict(connexion, fabriquer_offre):
    offre = fabriquer_offre(titre="Data Scientist")
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)
    enregistrer_verdict(
        connexion, offre, PERTINENTE, modele="m", empreinte=EMPREINTE, maintenant=MAINTENANT
    )

    enregistrer_offres(
        connexion, [offre.model_copy(update={"titre": "Data Scientist (H/F)"})], MAINTENANT
    )

    assert lire_offres_a_juger(connexion, EMPREINTE) == []


def test_le_verdict_enregistre_toutes_ses_informations(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion,
        offre,
        HORS_LIEU,
        modele="claude-haiku-5-5",
        empreinte=EMPREINTE,
        maintenant=MAINTENANT,
    )

    ligne = connexion.execute(
        "SELECT pertinente, critere, raison, modele, empreinte, date FROM verdicts"
    ).fetchone()
    assert ligne == (
        0,
        "lieu",
        "Poste à Londres.",
        "claude-haiku-5-5",
        EMPREINTE,
        MAINTENANT.isoformat(),
    )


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


def test_un_verdict_rendu_avec_une_autre_empreinte_est_perime(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    enregistrer_verdict(
        connexion, offre, HORS_LIEU, modele="m", empreinte="ancienne", maintenant=MAINTENANT
    )

    assert lire_offres_a_juger(connexion, "nouvelle") == [offre]


def test_un_ancien_verdict_sans_empreinte_est_perime(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)
    enregistrer_verdict(
        connexion, offre, HORS_LIEU, modele="m", empreinte=EMPREINTE, maintenant=MAINTENANT
    )
    connexion.execute("UPDATE verdicts SET empreinte = NULL")

    assert lire_offres_a_juger(connexion, EMPREINTE) == [offre]


def test_une_table_de_verdicts_sans_empreinte_est_migree(tmp_path):
    # La table des verdicts telle qu'elle existait avant l'ajout de l'empreinte
    chemin = tmp_path / "ancienne.db"
    ancienne = sqlite3.connect(chemin)
    ancienne.execute(
        "CREATE TABLE verdicts (plateforme TEXT, entreprise TEXT, id TEXT, pertinente INTEGER,"
        " critere TEXT, raison TEXT, modele TEXT, date TEXT)"
    )
    ancienne.execute(
        "INSERT INTO verdicts VALUES ('lever', 'alpha', '1', 0, 'lieu', 'r', 'm', 'd')"
    )
    ancienne.commit()
    ancienne.close()

    connexion = ouvrir_base(chemin)
    lignes = connexion.execute("SELECT id, empreinte FROM verdicts").fetchall()
    connexion.close()

    assert lignes == [("1", None)]  # l'ancien verdict est conservé, sans empreinte
