from types import SimpleNamespace

import pytest

from aicandidate.candidat import Candidat, CriteresCandidat
from aicandidate.classifieur import (
    MODELE_PAR_DEFAUT,
    Classifieur,
    ClassifieurClaude,
    ErreurClassement,
    calculer_empreinte,
)
from aicandidate.prompt import construire_systeme, formater_offre_pour_llm
from aicandidate.verdict import Verdict

VERDICT = Verdict(raison="Poste à Londres.", pertinente=False, critere="lieu")


class FauxClientAnthropic:
    """Imite client.messages.parse() du SDK : enregistre chaque appel et renvoie une réponse prévue.

    Aucun appel réseau, donc aucun coût : le vrai SDK n'est testé que par l'évaluation.
    """

    def __init__(self, verdict, stop_reason):
        self.verdict = verdict
        self.stop_reason = stop_reason
        self.appels = []
        self.messages = self  # pour que client.messages.parse(...) fonctionne

    def parse(self, **parametres):
        self.appels.append(parametres)
        return SimpleNamespace(
            parsed_output=self.verdict,
            stop_reason=self.stop_reason,
            usage=SimpleNamespace(input_tokens=1000, output_tokens=50),
        )


@pytest.fixture
def faux_anthropic():
    def _fabriquer(verdict=VERDICT, stop_reason="end_turn"):
        return FauxClientAnthropic(verdict, stop_reason)

    return _fabriquer


@pytest.fixture
def candidat():
    return Candidat(
        profil="Data scientist.",
        criteres=CriteresCandidat(
            type_poste="Data scientist.",
            lieu="Paris.",
            contrat="CDI.",
            experience="Au plus 5 ans.",
            profil="Correspond au profil.",
        ),
    )


def test_classifieur_claude_est_un_classifieur(candidat, faux_anthropic):
    assert isinstance(ClassifieurClaude(candidat, client=faux_anthropic()), Classifieur)


def test_renvoie_le_verdict_du_llm(candidat, faux_anthropic, fabriquer_offre):
    classifieur = ClassifieurClaude(candidat, client=faux_anthropic())

    assert classifieur.classer(fabriquer_offre()) == VERDICT


def test_envoie_le_prompt_systeme_du_candidat(candidat, faux_anthropic, fabriquer_offre):
    client = faux_anthropic()

    ClassifieurClaude(candidat, client=client).classer(fabriquer_offre())

    assert client.appels[0]["system"] == construire_systeme(candidat)


def test_envoie_l_offre_en_message_utilisateur(candidat, faux_anthropic, fabriquer_offre):
    client = faux_anthropic()
    offre = fabriquer_offre(titre="Data Analyst")

    ClassifieurClaude(candidat, client=client).classer(offre)

    assert client.appels[0]["messages"] == [
        {"role": "user", "content": formater_offre_pour_llm(offre)}
    ]


def test_demande_une_reponse_au_format_verdict(candidat, faux_anthropic, fabriquer_offre):
    client = faux_anthropic()

    ClassifieurClaude(candidat, client=client).classer(fabriquer_offre())

    assert client.appels[0]["output_format"] is Verdict


def test_modele_par_defaut_et_modele_choisi(candidat, faux_anthropic, fabriquer_offre):
    client_defaut, client_choisi = faux_anthropic(), faux_anthropic()

    ClassifieurClaude(candidat, client=client_defaut).classer(fabriquer_offre())
    ClassifieurClaude(candidat, client=client_choisi, modele="autre-modele").classer(
        fabriquer_offre()
    )

    assert client_defaut.appels[0]["model"] == MODELE_PAR_DEFAUT
    assert client_choisi.appels[0]["model"] == "autre-modele"


def test_un_appel_par_offre(candidat, faux_anthropic, fabriquer_offre):
    client = faux_anthropic()
    classifieur = ClassifieurClaude(candidat, client=client)

    for _ in range(3):
        classifieur.classer(fabriquer_offre())

    assert len(client.appels) == 3


def test_reponse_illisible_leve_une_erreur(candidat, faux_anthropic, fabriquer_offre):
    # Par exemple quand la réponse est coupée par la limite de tokens
    client = faux_anthropic(verdict=None, stop_reason="max_tokens")

    with pytest.raises(ErreurClassement, match="max_tokens"):
        ClassifieurClaude(candidat, client=client).classer(fabriquer_offre())


def test_effort_par_defaut_et_effort_choisi(candidat, faux_anthropic, fabriquer_offre):
    client_defaut, client_choisi = faux_anthropic(), faux_anthropic()

    ClassifieurClaude(candidat, client=client_defaut).classer(fabriquer_offre())
    ClassifieurClaude(candidat, client=client_choisi, effort="high").classer(fabriquer_offre())

    assert client_defaut.appels[0]["output_config"] == {"effort": "low"}
    assert client_choisi.appels[0]["output_config"] == {"effort": "high"}


# À ajouter à la fin de tests/test_classifieur.py,
# et ajouter calculer_empreinte à l'import depuis aicandidate.classifieur.


def test_meme_configuration_meme_empreinte(candidat, faux_anthropic):
    premier = ClassifieurClaude(candidat, client=faux_anthropic())
    second = ClassifieurClaude(candidat, client=faux_anthropic())

    assert premier.empreinte == second.empreinte


@pytest.mark.parametrize(
    "changement",
    [
        {"modele": "autre-modele"},
        {"effort": "high"},
    ],
    ids=["modele", "effort"],
)
def test_changer_le_modele_ou_l_effort_change_l_empreinte(candidat, faux_anthropic, changement):
    reference = ClassifieurClaude(candidat, client=faux_anthropic())
    modifie = ClassifieurClaude(candidat, client=faux_anthropic(), **changement)

    assert modifie.empreinte != reference.empreinte


def test_changer_le_profil_ou_un_critere_change_l_empreinte(candidat, faux_anthropic):
    reference = ClassifieurClaude(candidat, client=faux_anthropic())
    autre_profil = candidat.model_copy(update={"profil": "Data analyst."})
    autre_critere = candidat.model_copy(
        update={"criteres": candidat.criteres.model_copy(update={"lieu": "Lyon."})}
    )

    assert ClassifieurClaude(autre_profil, client=faux_anthropic()).empreinte != reference.empreinte
    assert ClassifieurClaude(autre_critere, client=faux_anthropic()).empreinte != (
        reference.empreinte
    )


def test_empreinte_courte_et_hexadecimale():
    empreinte = calculer_empreinte("prompt", "modele")

    assert len(empreinte) == 12
    assert set(empreinte) <= set("0123456789abcdef")


def test_empreinte_distingue_le_decoupage_des_elements():
    # Sans séparateur, ("ab", "c") et ("a", "bc") donneraient le même texte « abc »
    assert calculer_empreinte("ab", "c") != calculer_empreinte("a", "bc")


def test_compte_les_tokens_consommes(candidat, faux_anthropic, fabriquer_offre):
    classifieur = ClassifieurClaude(candidat, client=faux_anthropic())

    classifieur.classer(fabriquer_offre())
    classifieur.classer(fabriquer_offre())

    assert (classifieur.tokens_entree, classifieur.tokens_sortie) == (2000, 100)


def test_compte_aussi_les_tokens_d_une_reponse_illisible(candidat, faux_anthropic, fabriquer_offre):
    # Une réponse coupée est quand même facturée
    classifieur = ClassifieurClaude(candidat, client=faux_anthropic(verdict=None))

    with pytest.raises(ErreurClassement):
        classifieur.classer(fabriquer_offre())

    assert classifieur.tokens_sortie == 50
