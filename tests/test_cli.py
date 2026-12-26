from aicandidate.cli import formater_offre, main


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


def test_collecter_affiche_les_offres_et_le_total(tmp_path, monkeypatch, capsys, fabriquer_offre):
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
