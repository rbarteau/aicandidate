"""Le prompt du tri des offres : une partie fixe (consignes et candidat) et une partie variable
(l'offre).

Le code ne contient que la mécanique du tri. Tout ce qui est propre au candidat (profil, postes
visés, lieux…) vient de son fichier privé. La partie fixe passe en premier et ne change jamais
d'une offre à l'autre : c'est elle que l'API pourrait mettre en cache.
"""

from aicandidate.candidat import Candidat
from aicandidate.offres import Offre

# Au-delà, la fin de la description (souvent les avantages et le texte légal) est coupée
LONGUEUR_MAX_DESCRIPTION = 12000

SYSTEME = """\
Tu tries des offres d'emploi pour un candidat. Pour chaque offre, tu décides si elle est \
pertinente pour lui, d'après son profil et ses critères.

<profil_candidat>
{profil}
</profil_candidat>

<criteres>
Une offre est pertinente si elle remplit tous les critères suivants. Si elle n'en remplit pas \
un, indique le premier critère non rempli, dans l'ordre de cette liste.

{criteres}

autre : à utiliser seulement si l'offre ne convient pas pour une raison qui n'entre dans aucun \
des critères ci-dessus.
</criteres>

<regles>
- Une information absente de l'offre ne l'élimine pas : par exemple, une offre qui ne précise \
pas le type de contrat reste pertinente sur ce critère.
- En cas de doute, considère l'offre comme pertinente.
- Juge d'après le contenu de l'offre, pas d'après ce que tu sais de l'entreprise.
- Juge chaque critère d'après les missions et les compétences décrites dans l'offre, pas \
d'après son seul intitulé : un même intitulé recouvre des métiers différents selon les entreprises. 
- N'élimine pas une offre car un outil ou une technologie n'est pas mentionné(e) dans le profil du candidat \
le candidat peut apprendre de nouveaux outils.
- La raison est une phrase courte, en français, qui cite l'élément de l'offre qui justifie le \
verdict.
</regles>"""


def construire_systeme(candidat: Candidat) -> str:
    """La partie fixe du prompt, avec le profil et les critères du candidat."""
    criteres = "\n\n".join(
        f"{numero}. {nom} : {description.strip()}"
        for numero, (nom, description) in enumerate(candidat.criteres, start=1)
    )
    return SYSTEME.format(profil=candidat.profil, criteres=criteres)


def formater_offre_pour_llm(offre: Offre) -> str:
    """La partie variable du prompt : l'offre à juger."""
    lieux = " | ".join(offre.lieux) if offre.lieux else "non précisé"
    description = offre.description
    if len(description) > LONGUEUR_MAX_DESCRIPTION:
        description = description[:LONGUEUR_MAX_DESCRIPTION] + "\n[…]"
    return (
        "<offre>\n"
        f"<titre>{offre.titre}</titre>\n"
        f"<entreprise>{offre.entreprise}</entreprise>\n"
        f"<lieux>{lieux}</lieux>\n"
        f"<description>\n{description}\n</description>\n"
        "</offre>"
    )
