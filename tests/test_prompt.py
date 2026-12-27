import pytest

from aicandidate.candidat import Candidat, CriteresCandidat
from aicandidate.prompt import LONGUEUR_MAX_DESCRIPTION, construire_systeme, formater_offre_pour_llm


@pytest.fixture
def candidat():
    return Candidat(
        profil="Data scientist spécialisé en séries temporelles.",
        criteres=CriteresCandidat(
            type_poste="Data scientist.",
            lieu="Lyon.",
            contrat="CDI.",
            experience="Au plus 3 ans.",
            profil="Correspond au profil.",
        ),
    )


def test_systeme_contient_le_profil(candidat):
    assert "Data scientist spécialisé en séries temporelles." in construire_systeme(candidat)


def test_systeme_liste_les_criteres_numerotes_dans_l_ordre(candidat):
    assert (
        "1. type_poste : Data scientist.\n\n"
        "2. lieu : Lyon.\n\n"
        "3. contrat : CDI.\n\n"
        "4. experience : Au plus 3 ans.\n\n"
        "5. profil : Correspond au profil.\n\n"
        "autre : "
    ) in construire_systeme(candidat)


def test_description_des_criteres_nettoyee(candidat):
    # Les chaînes TOML sur plusieurs lignes commencent et finissent par des retours à la ligne
    candidat.criteres.lieu = "\nLyon.\n"

    assert "2. lieu : Lyon.\n\n3." in construire_systeme(candidat)


def test_offre_formatee_contient_ses_informations(fabriquer_offre):
    offre = fabriquer_offre(
        titre="Data Analyst",
        entreprise="veepee",
        lieux=["Saint-Denis", "Paris"],
        description="Analyse des ventes.",
    )

    assert formater_offre_pour_llm(offre) == (
        "<offre>\n"
        "<titre>Data Analyst</titre>\n"
        "<entreprise>veepee</entreprise>\n"
        "<lieux>Saint-Denis | Paris</lieux>\n"
        "<description>\nAnalyse des ventes.\n</description>\n"
        "</offre>"
    )


def test_offre_sans_lieu(fabriquer_offre):
    offre = fabriquer_offre(lieux=[])

    assert "<lieux>non précisé</lieux>" in formater_offre_pour_llm(offre)


def test_description_trop_longue_coupee(fabriquer_offre):
    offre = fabriquer_offre(description="a" * (LONGUEUR_MAX_DESCRIPTION + 500))

    texte = formater_offre_pour_llm(offre)

    assert "a" * LONGUEUR_MAX_DESCRIPTION + "\n[…]" in texte
    assert "a" * (LONGUEUR_MAX_DESCRIPTION + 1) not in texte


def test_description_a_la_limite_non_coupee(fabriquer_offre):
    offre = fabriquer_offre(description="a" * LONGUEUR_MAX_DESCRIPTION)

    assert "[…]" not in formater_offre_pour_llm(offre)
