"""Enregistrement des offres et de leurs verdicts dans une base SQLite.

Les verdicts sont dans une table à part : une base créée avant le tri par le LLM reste valide,
et une offre mise à jour lors d'une collecte garde son verdict.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from aicandidate.offres import Offre
from aicandidate.verdict import Verdict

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
);

CREATE TABLE IF NOT EXISTS verdicts (
    plateforme  TEXT NOT NULL,
    entreprise  TEXT NOT NULL,
    id          TEXT NOT NULL,
    pertinente  INTEGER NOT NULL,   -- 0 ou 1 : SQLite n'a pas de type booléen
    critere     TEXT,               -- NULL si l'offre est pertinente
    raison      TEXT NOT NULL,
    modele      TEXT NOT NULL,      -- le modèle qui a rendu le verdict
    empreinte   TEXT,               -- l'empreinte du prompt ; NULL pour les anciens verdicts
    date        TEXT NOT NULL,
    PRIMARY KEY (plateforme, entreprise, id),
    FOREIGN KEY (plateforme, entreprise, id) REFERENCES offres (plateforme, entreprise, id)
);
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

COLONNES_OFFRE = """
o.plateforme, o.entreprise, o.id, o.titre, o.url, o.lieux, o.date_derniere_publication,
o.description
"""

LECTURE = f"SELECT {COLONNES_OFFRE} FROM offres AS o ORDER BY o.rowid"

# La jointure externe garde les offres sans verdict. « IS NOT » compare aussi les NULL :
# un ancien verdict, sans empreinte, est considéré comme périmé.
LECTURE_A_JUGER = f"""
SELECT {COLONNES_OFFRE}
FROM offres AS o
LEFT JOIN verdicts AS v USING (plateforme, entreprise, id)
WHERE v.id IS NULL OR v.empreinte IS NOT ?
ORDER BY o.rowid
"""

LECTURE_PERTINENTES = f"""
SELECT {COLONNES_OFFRE}, v.raison
FROM offres AS o
JOIN verdicts AS v USING (plateforme, entreprise, id)
WHERE v.pertinente = 1
ORDER BY o.rowid
"""

# Un nouveau verdict remplace l'ancien, par exemple après une modification du prompt
INSERTION_VERDICT = """
INSERT INTO verdicts (
    plateforme, entreprise, id, pertinente, critere, raison, modele, empreinte, date
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (plateforme, entreprise, id) DO UPDATE SET
    pertinente = excluded.pertinente,
    critere = excluded.critere,
    raison = excluded.raison,
    modele = excluded.modele,
    empreinte = excluded.empreinte,
    date = excluded.date
"""


def ouvrir_base(chemin: str | Path) -> sqlite3.Connection:
    """Ouvre la base (créée si besoin) et s'assure que ses tables existent.

    Le chemin spécial ":memory:" ouvre une base temporaire, en mémoire.
    """
    if str(chemin) != ":memory:":
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(chemin)
    connexion.executescript(SCHEMA)  # executescript : le schéma contient deux instructions
    _ajouter_colonne_empreinte(connexion)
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


def lire_offres_a_juger(connexion: sqlite3.Connection, empreinte: str) -> list[Offre]:
    """Les offres sans verdict, ou dont le verdict a été rendu avec une autre empreinte."""
    return [_depuis_ligne(ligne) for ligne in connexion.execute(LECTURE_A_JUGER, (empreinte,))]


def enregistrer_verdict(
    connexion: sqlite3.Connection,
    offre: Offre,
    verdict: Verdict,
    modele: str,
    empreinte: str,
    maintenant: datetime,
) -> None:
    """Enregistre tout de suite le verdict d'une offre : un tri interrompu ne perd rien."""
    with connexion:
        connexion.execute(
            INSERTION_VERDICT,
            (
                offre.plateforme,
                offre.entreprise,
                offre.id,
                int(verdict.pertinente),
                verdict.critere,
                verdict.raison,
                modele,
                empreinte,
                maintenant.isoformat(),
            ),
        )


def lire_offres_pertinentes(connexion: sqlite3.Connection) -> list[tuple[Offre, str]]:
    """Les offres jugées pertinentes, chacune avec la raison donnée par le LLM."""
    return [
        (_depuis_ligne(ligne[:-1]), ligne[-1]) for ligne in connexion.execute(LECTURE_PERTINENTES)
    ]


def _ajouter_colonne_empreinte(connexion: sqlite3.Connection) -> None:
    """Migration : ajoute la colonne empreinte à une table de verdicts créée avant elle."""
    colonnes = {colonne[1] for colonne in connexion.execute("PRAGMA table_info(verdicts)")}
    if "empreinte" not in colonnes:
        with connexion:
            connexion.execute("ALTER TABLE verdicts ADD COLUMN empreinte TEXT")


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
