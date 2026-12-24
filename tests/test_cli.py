from datetime import UTC, datetime

from aicandidate.cli import formater_offre, main
from aicandidate.offres import Offre


def fabriquer_offre(**champs):
    """Une offre complète, dont on peut modifier n'importe quel champ."""
    valeurs = {
        "plateforme": "greenhouse",
        "entreprise": "alpha",
        "id": "1",
        "titre": "Data Scientist",
        "url": "https://exemple.com/1",
        "lieux": ["Paris, France"],
        "date_derniere_publication": datetime(2026, 9, 17, 6, 35, 11, tzinfo=UTC),
        "description": "Description courte",
    }
    valeurs.update(champs)
    return Offre(**valeurs)


def test_affiche_toutes_les_informations_de_l_offre():
    assert formater_offre(fabriquer_offre()) == (
        "2026-09-17 - alpha - Data Scientist - Paris, France (https://exemple.com/1)\n"
        "    Description courte"
    )


def test_affiche_tous_les_lieux_separes_par_des_virgules():
    ligne = formater_offre(fabriquer_offre(lieux=["Paris, France", "Bordeaux, France"]))

    assert " - Paris, France, Bordeaux, France (" in ligne


def test_une_offre_sans_date_affiche_date_inconnue():
    ligne = formater_offre(fabriquer_offre(date_derniere_publication=None))

    assert ligne.startswith("date inconnue - alpha")


def test_une_offre_sans_lieu_affiche_lieu_inconnu():
    ligne = formater_offre(fabriquer_offre(lieux=[]))

    assert " - lieu inconnu (" in ligne


def test_met_la_description_sur_une_seule_ligne():
    ligne = formater_offre(fabriquer_offre(description="Premier paragraphe.\nSecond paragraphe."))

    assert ligne.endswith("\n    Premier paragraphe. Second paragraphe.")


def test_tronque_une_description_de_plus_de_100_caracteres():
    ligne = formater_offre(fabriquer_offre(description="a" * 150))

    assert ligne.endswith("\n    " + "a" * 100 + "...")


def test_garde_entiere_une_description_de_100_caracteres_exactement():
    ligne = formater_offre(fabriquer_offre(description="a" * 100))

    assert ligne.endswith("\n    " + "a" * 100)


def test_collecter_affiche_les_offres_et_le_total(tmp_path, monkeypatch, capsys):
    # Arrange : un fichier de configuration et une fausse collecte
    config = tmp_path / "entreprises.toml"
    config.write_text(
        '[[entreprises]]\nnom = "Alpha"\nplateforme = "greenhouse"\nidentifiant = "alpha"\n',
        encoding="utf-8",
    )
    offre = fabriquer_offre()
    monkeypatch.setattr("aicandidate.cli.collecter", lambda entreprises, client: [offre])

    # Act
    main(["collecter", "--config", str(config)])

    # Assert
    sortie = capsys.readouterr().out
    assert formater_offre(offre) in sortie
    assert "Offres collectées : 1 (entreprises interrogées : 1)" in sortie
