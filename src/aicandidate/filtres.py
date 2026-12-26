"""Filtres appliqués en code aux offres, avant le tri par le LLM."""

from datetime import datetime, timedelta

from aicandidate.offres import Offre

AGE_MAX_PAR_DEFAUT = timedelta(days=90)


def filtrer_par_date(
    offres: list[Offre], maintenant: datetime, age_max: timedelta = AGE_MAX_PAR_DEFAUT
) -> list[Offre]:
    """Garde les offres publiées depuis au plus `age_max`, ainsi que les offres sans date.

    `maintenant` est passé en paramètre plutôt que lu sur l'horloge, pour que le
    résultat ne dépende pas du jour où la fonction est appelée. Il doit avoir un
    fuseau horaire, comme les dates des offres.
    """
    limite = maintenant - age_max
    return [
        offre
        for offre in offres
        if offre.date_derniere_publication is None or offre.date_derniere_publication >= limite
    ]
