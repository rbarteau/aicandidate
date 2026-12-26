"""Enregistrement des offres dans une base SQLite, pour ne jamais traiter deux fois la même."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from aicandidate.offres import Offre

SCHEMA = """
CREATE TABLE IF NOT EXISTS offres (
    plateforme                TEXT NOT NULL,
    entreprise                TEXT NOT NULL,
    id                        TEXT NOT NULL,
    titre                     TEXT NOT NULL,
    url                       TEXT NOT NULL,
    lieux                     TEXT NOT NULL,   -- liste encodée en JSON
    date_derniere_publication TEXT,            -- date ISO 8601, ou NULL
    description               TEXT NOT NULL,
    premiere_vue              TEXT NOT NULL,   -- date de la première collecte
    PRIMARY KEY (plateforme, entreprise, id)
)
"""

# Une offre déjà connue est mise à jour, sauf sa date de première vue
INSERTION = """
INSERT INTO offres (
    plateforme, entreprise, id, titre, url, lieux,
    date_derniere_publication, description, premiere_vue
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (plateforme, entreprise, id) DO UPDATE SET
    titre = excluded.titre,
    url = excluded.url,
    lieux = excluded.lieux,
    date_derniere_publication = excluded.date_derniere_publication,
    description = excluded.description
"""

LECTURE = """
SELECT plateforme, entreprise, id, titre, url, lieux, date_derniere_publication, description
FROM offres
ORDER BY rowid
"""


def ouvrir_base(chemin: str | Path) -> sqlite3.Connection:
    """Ouvre la base (créée si besoin) et s'assure que la table des offres existe.

    Le chemin spécial ":memory:" ouvre une base temporaire, en mémoire.
    """
    if str(chemin) != ":memory:":
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(chemin)
    connexion.execute(SCHEMA)
    connexion.commit()
    return connexion


def enregistrer_offres(
    connexion: sqlite3.Connection, offres: list[Offre], maintenant: datetime
) -> int:
    """Ajoute les nouvelles offres et met à jour celles déjà connues.

    Renvoie le nombre d'offres qui n'étaient pas encore dans la base.
    """
    avant = _compter_offres(connexion)
    lignes = [_vers_ligne(offre) + (maintenant.isoformat(),) for offre in offres]
    with connexion:  # une seule transaction : tout est enregistré, ou rien
        connexion.executemany(INSERTION, lignes)
    return _compter_offres(connexion) - avant


def lire_offres(connexion: sqlite3.Connection) -> list[Offre]:
    """Toutes les offres enregistrées, dans l'ordre où elles ont été vues pour la première fois."""
    return [_depuis_ligne(ligne) for ligne in connexion.execute(LECTURE)]


def _compter_offres(connexion: sqlite3.Connection) -> int:
    return connexion.execute("SELECT COUNT(*) FROM offres").fetchone()[0]


def _vers_ligne(offre: Offre) -> tuple:
    """Convertit une offre en valeurs SQLite : la liste en JSON, la date en texte ISO."""
    date = offre.date_derniere_publication
    return (
        offre.plateforme,
        offre.entreprise,
        offre.id,
        offre.titre,
        offre.url,
        json.dumps(offre.lieux, ensure_ascii=False),
        date.isoformat() if date is not None else None,
        offre.description,
    )


def _depuis_ligne(ligne: tuple) -> Offre:
    """L'opération inverse de _vers_ligne."""
    plateforme, entreprise, id_, titre, url, lieux, date, description = ligne
    return Offre(
        plateforme=plateforme,
        entreprise=entreprise,
        id=id_,
        titre=titre,
        url=url,
        lieux=json.loads(lieux),
        date_derniere_publication=datetime.fromisoformat(date) if date is not None else None,
        description=description,
    )
