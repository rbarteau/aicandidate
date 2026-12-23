"""Conversion du HTML des offres en texte brut, lisible par un LLM."""

from bs4 import BeautifulSoup

# Balises qui délimitent un bloc : leur contenu va sur sa propre ligne.
# Les autres balises (strong, em, a, span...) restent dans la phrase.
BALISES_DE_BLOC = [
    "p",
    "div",
    "li",
    "ul",
    "ol",
    "br",
    "tr",
    "table",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "section",
    "article",
    "blockquote",
]

# Marqueur de fin de bloc. Un caractère qui n'apparaît jamais dans un texte,
# pour ne pas le confondre avec les retours à la ligne du code HTML,
# qui ne valent qu'une espace.
_FIN_DE_BLOC = "\x00"


def html_vers_texte(html: str | None) -> str:
    """Renvoie le texte d'un fragment HTML : un bloc par ligne, sans ligne vide."""
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")

    # Un marqueur avant et après chaque bloc
    for balise in soup.find_all(BALISES_DE_BLOC):
        balise.insert_before(_FIN_DE_BLOC)
        balise.insert_after(_FIN_DE_BLOC)

    # On découpe sur les marqueurs, puis, dans chaque morceau, split() sans
    # argument réduit tous les blancs (espaces, retours à la ligne du code
    # source, espaces insécables) à une seule espace. Les morceaux vides
    # sont écartés : aucune ligne vide dans le résultat.
    morceaux = soup.get_text().split(_FIN_DE_BLOC)
    lignes = (" ".join(morceau.split()) for morceau in morceaux)
    return "\n".join(ligne for ligne in lignes if ligne)
