import json
from datetime import UTC, datetime

import pytest

from aicandidate.classifieur import Classifieur, ErreurClassement
from aicandidate.evaluation import (
    Evaluation,
    Exemple,
    Metriques,
    Resultat,
    calculer_metriques,
    charger_jeu,
    evaluer,
    rediger_rapport,
)
from aicandidate.verdict import Verdict

MAINTENANT = datetime(2026, 12, 28, tzinfo=UTC)
OUI = Verdict(raison="Poste data à Paris.", pertinente=True, critere=None)
LIEU = Verdict(raison="Poste à Londres.", pertinente=False, critere="lieu")
CONTRAT = Verdict(raison="Stage.", pertinente=False, critere="contrat")


@pytest.fixture
def fabriquer_exemple():
    def _fabriquer(titre="Data Scientist", pertinente=True, critere_bloquant=None, **champs):
        valeurs = {
            "cle": f"greenhouse:alpha:{titre}",
            "entreprise": "Alpha",
            "conseil": False,
            "titre": titre,
            "lieux": ["Paris"],
            "date_publication": "2026-12-01",
            "url": "https://exemple.com",
            "description": "Une offre.",
            "pertinente": pertinente,
            "critere_bloquant": critere_bloquant,
        }
        return Exemple(**(valeurs | champs))

    return _fabriquer


class ClassifieurScenarise(Classifieur):
    """Rend, pour chaque titre, les verdicts prévus passage après passage.

    Un verdict None simule une réponse illisible.
    """

    modele = "claude-haiku-5-5"
    empreinte = "v1"

    def __init__(self, scenario):
        self.scenario = {titre: list(verdicts) for titre, verdicts in scenario.items()}

    def classer(self, offre):
        verdict = self.scenario[offre.titre].pop(0)
        self.tokens_entree += 1000
        self.tokens_sortie += 100
        if verdict is None:
            raise ErreurClassement("illisible")
        return verdict


# ---------- Chargement du jeu ----------


def test_charge_le_jeu_et_ignore_les_lignes_vides(tmp_path, fabriquer_exemple):
    exemple = fabriquer_exemple()
    chemin = tmp_path / "jeu.jsonl"
    chemin.write_text(exemple.model_dump_json() + "\n\n", encoding="utf-8")

    assert charger_jeu(chemin) == [exemple]


def test_un_critere_inconnu_dans_le_jeu_est_refuse(tmp_path, fabriquer_exemple):
    ligne = json.loads(fabriquer_exemple().model_dump_json()) | {"critere_bloquant": "salaire"}
    chemin = tmp_path / "jeu.jsonl"
    chemin.write_text(json.dumps(ligne), encoding="utf-8")

    with pytest.raises(ValueError, match="critere_bloquant"):
        charger_jeu(chemin)


def test_la_cle_donne_plateforme_entreprise_et_identifiant(fabriquer_exemple):
    offre = fabriquer_exemple(cle="lever:shift:abc:def").vers_offre()

    assert (offre.plateforme, offre.entreprise, offre.id) == ("lever", "shift", "abc:def")


# ---------- Métriques ----------


def test_metriques_sur_des_valeurs_connues():
    paires = [(True, True)] * 3 + [(True, False)] + [(False, True)] * 2 + [(False, False)] * 4

    metriques = calculer_metriques(paires)

    assert metriques == Metriques(
        vrais_positifs=3, faux_negatifs=1, faux_positifs=2, vrais_negatifs=4
    )
    assert metriques.precision == 3 / 5
    assert metriques.rappel == 3 / 4
    assert metriques.exactitude == 7 / 10


def test_une_prediction_absente_est_ignoree():
    assert calculer_metriques([(True, None), (True, True)]) == Metriques(vrais_positifs=1)


def test_precision_indefinie_si_aucune_offre_retenue():
    metriques = calculer_metriques([(True, False), (False, False)])

    assert metriques.precision is None
    assert metriques.rappel == 0


# ---------- Vote majoritaire et stabilité ----------


@pytest.mark.parametrize(
    ("verdicts", "attendu"),
    [
        ([OUI, OUI, LIEU], True),
        ([OUI, LIEU, LIEU], False),
        ([OUI, LIEU, None], True),  # égalité : le doute profite à l'offre
        ([None, None, None], None),
    ],
    ids=["majorite_oui", "majorite_non", "egalite", "tout_illisible"],
)
def test_vote_majoritaire(fabriquer_exemple, verdicts, attendu):
    assert Resultat(fabriquer_exemple(), verdicts).pertinente is attendu


def test_critere_majoritaire_parmi_les_verdicts_negatifs(fabriquer_exemple):
    resultat = Resultat(fabriquer_exemple(), [LIEU, CONTRAT, LIEU, OUI])

    assert resultat.critere == "lieu"


@pytest.mark.parametrize(
    ("verdicts", "attendu"),
    [([LIEU, CONTRAT, LIEU], True), ([OUI, LIEU, OUI], False), ([OUI, OUI, None], False)],
    ids=["memes_verdicts_criteres_differents", "verdicts_differents", "reponse_illisible"],
)
def test_stabilite(fabriquer_exemple, verdicts, attendu):
    assert Resultat(fabriquer_exemple(), verdicts).stable is attendu


# ---------- Évaluation complète ----------


@pytest.fixture
def jeu(fabriquer_exemple):
    return [
        fabriquer_exemple(titre="Bonne offre stable"),
        fabriquer_exemple(titre="Bonne offre ratée"),
        fabriquer_exemple(titre="Hors lieu", pertinente=False, critere_bloquant="lieu"),
        fabriquer_exemple(titre="Stage instable", pertinente=False, critere_bloquant="contrat"),
    ]


@pytest.fixture
def scenario():
    return {
        "Bonne offre stable": [OUI, OUI, OUI],
        "Bonne offre ratée": [LIEU, LIEU, LIEU],
        "Hors lieu": [LIEU, CONTRAT, LIEU],
        "Stage instable": [OUI, CONTRAT, None],
    }


def test_evaluation_juge_chaque_offre_a_chaque_passage(jeu, scenario):
    evaluation = evaluer(jeu, ClassifieurScenarise(scenario), passages=3, maintenant=MAINTENANT)

    assert [len(r.verdicts) for r in evaluation.resultats] == [3, 3, 3, 3]
    assert evaluation.resultats[3].verdicts == [OUI, CONTRAT, None]


def test_evaluation_calcule_les_metriques(jeu, scenario):
    evaluation = evaluer(jeu, ClassifieurScenarise(scenario), passages=3, maintenant=MAINTENANT)

    # Le stage : OUI puis CONTRAT puis illisible, soit une égalité qui profite à l'offre
    assert evaluation.metriques_majoritaires == Metriques(
        vrais_positifs=1, faux_negatifs=1, faux_positifs=1, vrais_negatifs=1
    )
    assert evaluation.metriques_du_passage(1) == Metriques(
        vrais_positifs=1, faux_negatifs=1, faux_positifs=0, vrais_negatifs=2
    )
    assert [r.exemple.titre for r in evaluation.instables] == ["Stage instable"]
    assert evaluation.accord_critere == 1.0  # « Hors lieu » : critère majoritaire lieu


def test_evaluation_mesure_les_tokens_et_le_cout(jeu, scenario):
    classifieur = ClassifieurScenarise(scenario)
    classifieur.tokens_entree = 5000  # consommés avant l'évaluation : à ne pas compter

    evaluation = evaluer(jeu, classifieur, passages=3, maintenant=MAINTENANT)

    assert (evaluation.tokens_entree, evaluation.tokens_sortie) == (12_000, 1_200)
    assert evaluation.cout_dollars == pytest.approx((12_000 * 0.10 + 1_200 * 0.50) / 1e6)


def test_cout_inconnu_pour_un_modele_sans_tarif(jeu):
    evaluation = Evaluation(
        resultats=[],
        modele="modele-inconnu",
        empreinte="v1",
        passages=1,
        debut=MAINTENANT,
        duree_secondes=0,
        tokens_entree=10,
        tokens_sortie=10,
    )

    assert evaluation.cout_dollars is None


def test_le_rapport_presente_les_resultats_et_les_erreurs(jeu, scenario):
    evaluation = evaluer(jeu, ClassifieurScenarise(scenario), passages=3, maintenant=MAINTENANT)

    rapport = rediger_rapport(evaluation)

    assert "dont 2 pertinentes" in rapport
    assert "| **Vote majoritaire** | **50%** | **50%** | **50%** |" in rapport
    assert "| **Étiquetée pertinente** | 1 | 1 |" in rapport
    assert "- **Stabilité** : 3 offres sur 4" in rapport
    assert "empreinte du prompt : `v1`" in rapport
    assert "- **Bonne offre ratée** (Alpha) : étiquette pertinente ; verdicts " in rapport
    assert "Raison du LLM : Poste à Londres." in rapport
    assert "non (contrat) / illisible" in rapport


def test_le_rapport_indique_aucune_erreur_quand_il_n_y_en_a_pas(fabriquer_exemple):
    exemples = [fabriquer_exemple(titre="Parfaite")]
    classifieur = ClassifieurScenarise({"Parfaite": [OUI]})

    rapport = rediger_rapport(evaluer(exemples, classifieur, passages=1, maintenant=MAINTENANT))

    assert rapport.count("Aucune.") == 3
