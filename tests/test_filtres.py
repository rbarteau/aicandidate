from datetime import UTC, datetime, timedelta

from aicandidate.filtres import filtrer_par_date

MAINTENANT = datetime(2026, 12, 26, tzinfo=UTC)


def il_y_a(**duree):
    """La date située à une durée donnée avant MAINTENANT, par exemple il_y_a(days=10)."""
    return MAINTENANT - timedelta(**duree)


def test_garde_une_offre_recente_et_ecarte_une_offre_ancienne(fabriquer_offre):
    recente = fabriquer_offre(id="recente", date_derniere_publication=il_y_a(days=10))
    ancienne = fabriquer_offre(id="ancienne", date_derniere_publication=il_y_a(days=200))

    offres = filtrer_par_date([recente, ancienne], maintenant=MAINTENANT)

    assert [offre.id for offre in offres] == ["recente"]


def test_garde_une_offre_sans_date(fabriquer_offre):
    sans_date = fabriquer_offre(id="sans_date", date_derniere_publication=None)

    offres = filtrer_par_date([sans_date], maintenant=MAINTENANT)

    assert [offre.id for offre in offres] == ["sans_date"]


def test_garde_une_offre_publiee_exactement_a_la_limite(fabriquer_offre):
    # La limite de 90 jours est incluse : une offre publiée exactement 90 jours
    # avant est gardée, une offre publiée une seconde plus tôt est écartée.
    a_la_limite = fabriquer_offre(id="a_la_limite", date_derniere_publication=il_y_a(days=90))
    juste_avant = fabriquer_offre(
        id="juste_avant", date_derniere_publication=il_y_a(days=90, seconds=1)
    )

    offres = filtrer_par_date([a_la_limite, juste_avant], maintenant=MAINTENANT)

    assert [offre.id for offre in offres] == ["a_la_limite"]


def test_une_liste_vide_donne_une_liste_vide():
    assert filtrer_par_date([], maintenant=MAINTENANT) == []


def test_prend_en_compte_un_age_maximal_personnalise(fabriquer_offre):
    vingt_jours = fabriquer_offre(id="vingt_jours", date_derniere_publication=il_y_a(days=20))
    quarante_jours = fabriquer_offre(id="quarante_jours", date_derniere_publication=il_y_a(days=40))

    offres = filtrer_par_date(
        [vingt_jours, quarante_jours], maintenant=MAINTENANT, age_max=timedelta(days=30)
    )

    assert [offre.id for offre in offres] == ["vingt_jours"]


def test_conserve_l_ordre_des_offres(fabriquer_offre):
    offres_initiales = [
        fabriquer_offre(id=nom, date_derniere_publication=il_y_a(days=jours))
        for nom, jours in [("c", 30), ("a", 10), ("b", 20)]
    ]

    offres = filtrer_par_date(offres_initiales, maintenant=MAINTENANT)

    assert [offre.id for offre in offres] == ["c", "a", "b"]
