import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from aicandidate.classifieur import EFFORT_PAR_DEFAUT, MODELE_PAR_DEFAUT, Classifieur
from aicandidate.cli import formater_offre, main
from aicandidate.filtres import AGE_MAX_PAR_DEFAUT
from aicandidate.stockage import enregistrer_offres, ouvrir_base
from aicandidate.verdict import Verdict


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


class FauxClassifieur(Classifieur):
    """Juge pertinentes les offres dont le titre contient « Data »."""

    modele = "faux-modele"
    empreinte = "v1"

    def classer(self, offre):
        if "Data" in offre.titre:
            return Verdict(raison="Poste data à Paris.", pertinente=True, critere=None)
        return Verdict(raison="Poste commercial.", pertinente=False, critere="type_poste")


@pytest.fixture
def base_avec_offres(tmp_path, fabriquer_offre):
    chemin = tmp_path / "test.db"
    connexion = ouvrir_base(chemin)
    offres = [fabriquer_offre(titre="Data Scientist"), fabriquer_offre(titre="Commercial")]
    enregistrer_offres(connexion, offres, maintenant=datetime.now(UTC))
    connexion.close()
    return chemin


@pytest.fixture
def faux_classifieur(monkeypatch):
    """Remplace le vrai classifieur et retient les options reçues : aucun appel au LLM."""
    options = {}

    def _creer(chemin_candidat, modele, effort):
        options.update(candidat=chemin_candidat, modele=modele, effort=effort)
        return FauxClassifieur()

    monkeypatch.setattr("aicandidate.cli.creer_classifieur", _creer)
    return options


def test_trier_juge_les_offres_et_affiche_le_bilan(base_avec_offres, faux_classifieur, capsys):
    main(["trier", "--base", str(base_avec_offres)])

    sortie = capsys.readouterr().out
    assert "Offres jugées : 2 (pertinentes : 1)" in sortie
    assert "Offres ignorées après une erreur : 0" in sortie
    assert "Offres restant à juger : 0" in sortie


def test_trier_respecte_la_limite(base_avec_offres, faux_classifieur, capsys):
    main(["trier", "--base", str(base_avec_offres), "--limite", "1"])

    sortie = capsys.readouterr().out
    assert "Offres jugées : 1" in sortie
    assert "Offres restant à juger : 1" in sortie


def test_trier_options_par_defaut(base_avec_offres, faux_classifieur):
    main(["trier", "--base", str(base_avec_offres)])

    assert faux_classifieur == {
        "candidat": Path("config/candidat.toml"),
        "modele": MODELE_PAR_DEFAUT,
        "effort": EFFORT_PAR_DEFAUT,
    }


def test_trier_transmet_les_options_choisies(base_avec_offres, faux_classifieur, tmp_path):
    main(
        [
            "trier",
            "--base",
            str(base_avec_offres),
            "--candidat",
            str(tmp_path / "moi.toml"),
            "--modele",
            "autre-modele",
            "--effort",
            "high",
        ]
    )

    assert faux_classifieur == {
        "candidat": tmp_path / "moi.toml",
        "modele": "autre-modele",
        "effort": "high",
    }


def test_effort_inconnu_refuse(base_avec_offres, faux_classifieur):
    with pytest.raises(SystemExit):
        main(["trier", "--base", str(base_avec_offres), "--effort", "maximal"])


def test_pertinentes_affiche_seulement_les_offres_retenues_avec_leur_raison(
    base_avec_offres, faux_classifieur, capsys
):
    main(["trier", "--base", str(base_avec_offres)])
    capsys.readouterr()  # on vide la sortie du tri

    main(["pertinentes", "--base", str(base_avec_offres)])

    sortie = capsys.readouterr().out
    assert "Data Scientist" in sortie
    assert "    Poste data à Paris." in sortie
    assert "Commercial" not in sortie
    assert "Offres pertinentes : 1" in sortie


def test_evaluer_ecrit_le_rapport(tmp_path, faux_classifieur, capsys):
    jeu = tmp_path / "jeu.jsonl"
    exemples = [
        {"titre": "Data Scientist", "pertinente": True, "critere_bloquant": None},
        {"titre": "Commercial", "pertinente": False, "critere_bloquant": "type_poste"},
    ]
    jeu.write_text(
        "\n".join(
            json.dumps(
                {
                    "cle": f"lever:alpha:{numero}",
                    "entreprise": "Alpha",
                    "conseil": False,
                    "lieux": ["Paris"],
                    "date_publication": None,
                    "url": "https://exemple.com",
                    "description": "Une offre.",
                }
                | exemple
            )
            for numero, exemple in enumerate(exemples)
        ),
        encoding="utf-8",
    )
    rapport = tmp_path / "resultats" / "rapport.md"

    main(["evaluer", "--jeu", str(jeu), "--rapport", str(rapport), "--passages", "2"])

    sortie = capsys.readouterr().out
    assert "Précision : 100%" in sortie
    assert "Rappel : 100%" in sortie
    assert "Offres instables : 0 sur 2" in sortie
    assert "Passages : 2 par offre" in rapport.read_text(encoding="utf-8")
