from datetime import UTC, datetime, timedelta

import pytest

from aicandidate.stockage import enregistrer_offres, lire_offres, ouvrir_base

MAINTENANT = datetime(2026, 12, 26, tzinfo=UTC)


@pytest.fixture
def connexion():
    connexion = ouvrir_base(":memory:")
    yield connexion
    connexion.close()


def test_relit_une_offre_enregistree_a_l_identique(connexion, fabriquer_offre):
    offre = fabriquer_offre(lieux=["Paris, France", "Bordeaux, France"])

    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    assert lire_offres(connexion) == [offre]


def test_relit_une_offre_sans_date_ni_lieu(connexion, fabriquer_offre):
    offre = fabriquer_offre(date_derniere_publication=None, lieux=[])

    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    assert lire_offres(connexion) == [offre]


def test_conserve_les_caracteres_speciaux(connexion, fabriquer_offre):
    offre = fabriquer_offre(titre="Data Scientist 🇫🇷 - l'équipe R&D", lieux=["東京"])

    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    assert lire_offres(connexion) == [offre]


def test_une_offre_enregistree_deux_fois_n_est_stockee_qu_une_fois(connexion, fabriquer_offre):
    offre = fabriquer_offre()

    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)

    assert lire_offres(connexion) == [offre]


def test_renvoie_le_nombre_de_nouvelles_offres(connexion, fabriquer_offre):
    premiere, seconde, troisieme = fabriquer_offre(), fabriquer_offre(), fabriquer_offre()

    assert enregistrer_offres(connexion, [premiere, seconde], maintenant=MAINTENANT) == 2
    assert enregistrer_offres(connexion, [seconde, troisieme], maintenant=MAINTENANT) == 1


def test_met_a_jour_une_offre_deja_connue(connexion, fabriquer_offre):
    originale = fabriquer_offre(id="42", titre="Data Scientist")
    modifiee = originale.model_copy(
        update={"titre": "Senior Data Scientist", "description": "Nouvelle description"}
    )

    enregistrer_offres(connexion, [originale], maintenant=MAINTENANT)
    enregistrer_offres(connexion, [modifiee], maintenant=MAINTENANT)

    assert lire_offres(connexion) == [modifiee]


def test_la_premiere_vue_ne_change_pas_lors_d_une_mise_a_jour(connexion, fabriquer_offre):
    offre = fabriquer_offre()
    plus_tard = MAINTENANT + timedelta(days=7)

    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)
    enregistrer_offres(connexion, [offre], maintenant=plus_tard)

    (premiere_vue,) = connexion.execute("SELECT premiere_vue FROM offres").fetchone()
    assert premiere_vue == MAINTENANT.isoformat()


def test_les_offres_sont_conservees_d_une_ouverture_a_l_autre(tmp_path, fabriquer_offre):
    chemin = tmp_path / "donnees" / "aicandidate.db"
    offre = fabriquer_offre()

    connexion = ouvrir_base(chemin)
    enregistrer_offres(connexion, [offre], maintenant=MAINTENANT)
    connexion.close()

    connexion = ouvrir_base(chemin)
    assert lire_offres(connexion) == [offre]
    connexion.close()
