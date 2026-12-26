from datetime import UTC, datetime, timedelta

from aicandidate.cli import formater_offre, main
from aicandidate.filtres import AGE_MAX_PAR_DEFAUT


def test_affiche_toutes_les_informations_de_l_offre(fabriquer_offre):
    assert formater_offre(fabriquer_offre()) == (
        "2026-09-17 - alpha - Data Scientist - Paris, France (https://exemple.com/1)"
    )


def test_affiche_tous_les_lieux_separes_par_des_virgules(fabriquer_offre):
    ligne = formater_offre(fabriquer_offre(lieux=["Paris, France", "Bordeaux, France"]))

    assert " - Paris, France, Bordeaux, France (" in ligne


def test_une_offre_sans_date_affiche_date_inconnue(fabriquer_offre):
    ligne = formater_offre(fabriquer_offre(date_derniere_publication=None))

    assert ligne.startswith("date inconnue - alpha")


def test_une_offre_sans_lieu_affiche_lieu_inconnu(fabriquer_offre):
    ligne = formater_offre(fabriquer_offre(lieux=[]))

    assert " - lieu inconnu (" in ligne


def test_collecter_affiche_seulement_les_offres_recentes(
    tmp_path, monkeypatch, capsys, fabriquer_offre
):
    config = tmp_path / "entreprises.toml"
    config.write_text(
        '[[entreprises]]\nnom = "Alpha"\nplateforme = "greenhouse"\nidentifiant = "alpha"\n',
        encoding="utf-8",
    )
    maintenant = datetime.now(UTC)
    recente = fabriquer_offre(
        titre="Offre récente",
        date_derniere_publication=maintenant - AGE_MAX_PAR_DEFAUT + timedelta(days=1),
    )
    ancienne = fabriquer_offre(
        titre="Offre ancienne",
        date_derniere_publication=maintenant - AGE_MAX_PAR_DEFAUT - timedelta(days=1),
    )
    monkeypatch.setattr(
        "aicandidate.cli.collecter", lambda entreprises, client: [recente, ancienne]
    )

    main(["collecter", "--config", str(config), "--base", str(tmp_path / "test.db")])

    sortie = capsys.readouterr().out
    assert "Nouvelles offres : 1" in sortie
    assert "Offre récente" in sortie
    assert "Offre ancienne" not in sortie
    assert "Offres collectées : 2 (entreprises interrogées : 1)" in sortie
    assert f"Offres de moins de {AGE_MAX_PAR_DEFAUT.days} jours : 1" in sortie
