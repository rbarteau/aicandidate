"""Tests de la conversion HTML -> texte brut.

Objectif : un texte lisible par un LLM et économe en jetons.
- toutes les balises disparaissent, les entités HTML sont décodées ;
- chaque bloc (paragraphe, élément de liste, titre, saut de ligne) est sur sa propre ligne ;
- aucune ligne vide, aucun espace superflu.
"""

import pytest

from aicandidate.texte import html_vers_texte

# --- Le contenu ----------------------------------------------------------------


def test_retire_les_balises():
    assert html_vers_texte("<p>Data <strong>Scientist</strong></p>") == "Data Scientist"


def test_ne_coupe_pas_les_mots_aux_balises_de_mise_en_forme():
    # Les balises "en ligne" (gras, italique, lien, span) ne doivent pas
    # introduire de retour à la ligne au milieu d'une phrase.
    html = '<p>We use <em>Python</em> and <a href="https://exemple.com">SQL</a> daily</p>'
    assert html_vers_texte(html) == "We use Python and SQL daily"


def test_garde_un_texte_sans_html_tel_quel():
    assert html_vers_texte("Data Scientist") == "Data Scientist"


# --- Les entités HTML ----------------------------------------------------------


@pytest.mark.parametrize(
    ("html", "attendu"),
    [
        ("R&amp;D", "R&D"),
        ("Paris &ndash; France", "Paris – France"),
        ("BlaBlaCar&rsquo;s team", "BlaBlaCar’s team"),
        ("int&eacute;ressement", "intéressement"),
    ],
    ids=["esperluette", "tiret", "apostrophe", "accent"],
)
def test_decode_les_entites(html, attendu):
    assert html_vers_texte(html) == attendu


def test_une_espace_insecable_devient_une_espace_simple():
    assert html_vers_texte("Hybrid&nbsp;&nbsp;position") == "Hybrid position"


# --- Les blocs et les retours à la ligne ---------------------------------------


def test_separe_les_paragraphes_par_un_retour_a_la_ligne():
    html = "<p>Premier paragraphe.</p><p>Second paragraphe.</p>"
    assert html_vers_texte(html) == "Premier paragraphe.\nSecond paragraphe."


def test_met_chaque_element_de_liste_sur_sa_ligne():
    html = "<ul><li>Python</li><li>SQL</li><li>Docker</li></ul>"
    assert html_vers_texte(html) == "Python\nSQL\nDocker"


def test_un_saut_de_ligne_br_devient_un_retour_a_la_ligne():
    assert html_vers_texte("Ligne 1<br>Ligne 2") == "Ligne 1\nLigne 2"


def test_met_les_titres_sur_leur_propre_ligne():
    html = "<h2>Your qualifications</h2><p>5+ years of experience</p>"
    assert html_vers_texte(html) == "Your qualifications\n5+ years of experience"


def test_les_blocs_imbriques_ne_creent_pas_de_lignes_vides():
    # Structure fréquente chez Lever : un paragraphe dans chaque élément de liste.
    html = "<div><li><p>Design services</p></li><li><p>Write tests</p></li></div>"
    assert html_vers_texte(html) == "Design services\nWrite tests"


# --- Les espaces superflus -----------------------------------------------------


def test_reduit_les_espaces_multiples_a_un_seul():
    assert html_vers_texte("<p>Data     Scientist</p>") == "Data Scientist"


def test_ignore_les_retours_a_la_ligne_du_code_source_html():
    # Dans le code HTML, un retour à la ligne n'est qu'une espace.
    html = "<p>We are looking\n   for a Data Scientist</p>"
    assert html_vers_texte(html) == "We are looking for a Data Scientist"


def test_supprime_les_lignes_vides():
    html = "<p>Avant</p><p></p><p>&nbsp;</p><br><br><p>Après</p>"
    assert html_vers_texte(html) == "Avant\nAprès"


def test_retire_les_espaces_en_debut_et_fin_de_ligne():
    html = "<p>   Avant   </p><p>  Après  </p>"
    assert html_vers_texte(html) == "Avant\nAprès"


# --- Les entrées vides -----------------------------------------------------------


@pytest.mark.parametrize(
    "html", ["", None, "   ", "<p></p>"], ids=["vide", "none", "espaces", "balise_vide"]
)
def test_une_entree_sans_contenu_donne_un_texte_vide(html):
    assert html_vers_texte(html) == ""
