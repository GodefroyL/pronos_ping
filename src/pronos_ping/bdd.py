"""Base SQLite locale (copie de travail de la base distante).

Le schéma suit le diagramme de données, avec ces adaptations liées à SQL :
- les champs « liste » (utilisateur.pronos, utilisateur.ligue_rejointes, ligue.utilisateurs)
  ne sont pas stockés : ils se déduisent de la table prono et de la table de liaison
  utilisateur_ligue ;
- match.resultat (dict) est stocké en JSON texte ;
- le mot de passe (mdp) n'est jamais stocké localement : il ne circule que vers l'API ;
- match.sexe est ajouté (filtre « sexe » de l'écran d'accueil) ;
- prono.id_prono reste NULL tant que le serveur ne l'a pas attribué, et
  prono.synchronise vaut 0 tant que le prono n'a pas été envoyé.
"""

import json
import os
import sqlite3
from contextlib import contextmanager

from src.pronos_ping import config

_chemin = config.NOM_BDD
_initialisees = set()

SCHEMA = """
CREATE TABLE IF NOT EXISTS joueur (
    id_joueur INTEGER PRIMARY KEY,
    nom       TEXT NOT NULL,
    pays      TEXT
);

CREATE TABLE IF NOT EXISTS match (
    id_match    INTEGER PRIMARY KEY,
    championnat TEXT NOT NULL,
    tour        TEXT NOT NULL,
    sexe        TEXT,
    id_joueur_1 INTEGER NOT NULL REFERENCES joueur(id_joueur),
    id_joueur_2 INTEGER NOT NULL REFERENCES joueur(id_joueur),
    resultat    TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS utilisateur (
    id_utilisateur  INTEGER PRIMARY KEY,
    pseudo          TEXT NOT NULL,
    pays            TEXT,
    mail            TEXT,
    points_victoire INTEGER NOT NULL DEFAULT 0,
    points_score    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ligue (
    id_ligue INTEGER PRIMARY KEY,
    nom      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS utilisateur_ligue (
    id_utilisateur INTEGER NOT NULL,
    id_ligue       INTEGER NOT NULL,
    PRIMARY KEY (id_utilisateur, id_ligue)
);

CREATE TABLE IF NOT EXISTS prono (
    id_local        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_prono        INTEGER UNIQUE,
    id_match        INTEGER NOT NULL,
    id_utilisateur  INTEGER NOT NULL,
    score_joueur_1  INTEGER NOT NULL,
    score_joueur_2  INTEGER NOT NULL,
    reussi_victoire INTEGER,
    reussi_score    INTEGER,
    synchronise     INTEGER NOT NULL DEFAULT 0,
    UNIQUE (id_match, id_utilisateur)
);

CREATE TABLE IF NOT EXISTS meta (
    cle    TEXT PRIMARY KEY,
    valeur TEXT
);
"""

_POINTS = {
    "general": "u.points_victoire + u.points_score",
    "victoire": "u.points_victoire",
    "score": "u.points_score",
}


def configurer(chemin: str) -> None:
    """Choisit le fichier SQLite (à appeler avant tout accès, au démarrage de l'app)."""
    global _chemin
    _chemin = chemin


@contextmanager
def connexion():
    dossier = os.path.dirname(_chemin)
    if dossier:
        os.makedirs(dossier, exist_ok=True)
    con = sqlite3.connect(_chemin)
    con.row_factory = sqlite3.Row
    try:
        if _chemin not in _initialisees:
            con.executescript(SCHEMA)
            _initialisees.add(_chemin)
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


# --- meta (session, dernière synchro...) -------------------------------------------------

def get_meta(cle: str, defaut=None):
    with connexion() as con:
        ligne = con.execute("SELECT valeur FROM meta WHERE cle = ?", (cle,)).fetchone()
    return ligne["valeur"] if ligne else defaut


def set_meta(cle: str, valeur) -> None:
    with connexion() as con:
        con.execute(
            "INSERT INTO meta (cle, valeur) VALUES (?, ?) "
            "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
            (cle, None if valeur is None else str(valeur)),
        )


def supprimer_meta(*cles: str) -> None:
    with connexion() as con:
        con.executemany("DELETE FROM meta WHERE cle = ?", [(c,) for c in cles])


# --- écriture (données venant de l'API) ------------------------------------------------

def upsert_joueurs(joueurs: list[dict]) -> None:
    with connexion() as con:
        con.executemany(
            "INSERT INTO joueur (id_joueur, nom, pays) VALUES (:id_joueur, :nom, :pays) "
            "ON CONFLICT(id_joueur) DO UPDATE SET nom = excluded.nom, pays = excluded.pays",
            [{"id_joueur": j["id_joueur"], "nom": j["nom"], "pays": j.get("pays")} for j in joueurs],
        )


def upsert_matchs(matchs: list[dict]) -> None:
    lignes = [
        {
            "id_match": m["id_match"],
            "championnat": m["championnat"],
            "tour": m["tour"],
            "sexe": m.get("sexe"),
            "id_joueur_1": m["id_joueur_1"],
            "id_joueur_2": m["id_joueur_2"],
            "resultat": json.dumps(m.get("resultat") or {}),
        }
        for m in matchs
    ]
    with connexion() as con:
        con.executemany(
            "INSERT INTO match (id_match, championnat, tour, sexe, id_joueur_1, id_joueur_2, resultat) "
            "VALUES (:id_match, :championnat, :tour, :sexe, :id_joueur_1, :id_joueur_2, :resultat) "
            "ON CONFLICT(id_match) DO UPDATE SET championnat = excluded.championnat, "
            "tour = excluded.tour, sexe = excluded.sexe, id_joueur_1 = excluded.id_joueur_1, "
            "id_joueur_2 = excluded.id_joueur_2, resultat = excluded.resultat",
            lignes,
        )


def upsert_utilisateurs(utilisateurs: list[dict]) -> None:
    lignes = [
        {
            "id_utilisateur": u["id_utilisateur"],
            "pseudo": u["pseudo"],
            "pays": u.get("pays"),
            "mail": u.get("mail"),
            "points_victoire": u.get("points_victoire", 0),
            "points_score": u.get("points_score", 0),
        }
        for u in utilisateurs
    ]
    with connexion() as con:
        # COALESCE : l'API publique n'envoie pas le mail, on garde celui déjà connu.
        con.executemany(
            "INSERT INTO utilisateur (id_utilisateur, pseudo, pays, mail, points_victoire, points_score) "
            "VALUES (:id_utilisateur, :pseudo, :pays, :mail, :points_victoire, :points_score) "
            "ON CONFLICT(id_utilisateur) DO UPDATE SET pseudo = excluded.pseudo, "
            "pays = excluded.pays, mail = COALESCE(excluded.mail, utilisateur.mail), "
            "points_victoire = excluded.points_victoire, points_score = excluded.points_score",
            lignes,
        )


def remplacer_ligues(ligues: list[dict]) -> None:
    """Remplace toutes les ligues et leurs membres par ceux envoyés par l'API."""
    with connexion() as con:
        con.execute("DELETE FROM ligue")
        con.execute("DELETE FROM utilisateur_ligue")
        for ligue in ligues:
            con.execute("INSERT INTO ligue (id_ligue, nom) VALUES (?, ?)", (ligue["id_ligue"], ligue["nom"]))
            con.executemany(
                "INSERT OR IGNORE INTO utilisateur_ligue (id_utilisateur, id_ligue) VALUES (?, ?)",
                [(id_u, ligue["id_ligue"]) for id_u in ligue.get("utilisateurs", [])],
            )


def upsert_pronos_serveur(pronos: list[dict]) -> None:
    """Enregistre les pronos du serveur, sans écraser ceux modifiés localement et pas encore envoyés."""
    lignes = [
        {
            "id_prono": p.get("id_prono"),
            "id_match": p["id_match"],
            "id_utilisateur": p["id_utilisateur"],
            "score_joueur_1": p["score_joueur_1"],
            "score_joueur_2": p["score_joueur_2"],
            "reussi_victoire": p.get("reussi_victoire"),
            "reussi_score": p.get("reussi_score"),
        }
        for p in pronos
    ]
    with connexion() as con:
        con.executemany(
            "INSERT INTO prono (id_prono, id_match, id_utilisateur, score_joueur_1, score_joueur_2, "
            "reussi_victoire, reussi_score, synchronise) "
            "VALUES (:id_prono, :id_match, :id_utilisateur, :score_joueur_1, :score_joueur_2, "
            ":reussi_victoire, :reussi_score, 1) "
            "ON CONFLICT(id_match, id_utilisateur) DO UPDATE SET id_prono = excluded.id_prono, "
            "score_joueur_1 = excluded.score_joueur_1, score_joueur_2 = excluded.score_joueur_2, "
            "reussi_victoire = excluded.reussi_victoire, reussi_score = excluded.reussi_score, "
            "synchronise = 1 WHERE prono.synchronise = 1",
            lignes,
        )


# --- pronos saisis dans l'app ---------------------------------------------------------

def enregistrer_prono(id_utilisateur: int, id_match: int, score_1: int, score_2: int) -> None:
    """Crée ou modifie le prono local ; il sera envoyé à la prochaine synchronisation."""
    with connexion() as con:
        con.execute(
            "INSERT INTO prono (id_match, id_utilisateur, score_joueur_1, score_joueur_2, synchronise) "
            "VALUES (?, ?, ?, ?, 0) "
            "ON CONFLICT(id_match, id_utilisateur) DO UPDATE SET "
            "score_joueur_1 = excluded.score_joueur_1, score_joueur_2 = excluded.score_joueur_2, "
            "reussi_victoire = NULL, reussi_score = NULL, synchronise = 0",
            (id_match, id_utilisateur, score_1, score_2),
        )


def pronos_a_envoyer(id_utilisateur: int) -> list[dict]:
    with connexion() as con:
        lignes = con.execute(
            "SELECT id_match, score_joueur_1, score_joueur_2 FROM prono "
            "WHERE id_utilisateur = ? AND synchronise = 0",
            (id_utilisateur,),
        ).fetchall()
    return [dict(l) for l in lignes]


def marquer_pronos_envoyes(id_utilisateur: int, pronos_serveur: list[dict]) -> None:
    """Applique la réponse du serveur (id_prono, reussi_*) aux pronos qui viennent d'être envoyés.

    La condition sur les scores évite de marquer « envoyé » un prono modifié pendant l'envoi.
    """
    with connexion() as con:
        for p in pronos_serveur:
            con.execute(
                "UPDATE prono SET id_prono = ?, reussi_victoire = ?, reussi_score = ?, synchronise = 1 "
                "WHERE id_match = ? AND id_utilisateur = ? AND score_joueur_1 = ? AND score_joueur_2 = ?",
                (
                    p.get("id_prono"), p.get("reussi_victoire"), p.get("reussi_score"),
                    p["id_match"], id_utilisateur, p["score_joueur_1"], p["score_joueur_2"],
                ),
            )


# --- lecture ------------------------------------------------------------------------

def _match_depuis_ligne(ligne: sqlite3.Row) -> dict:
    match = dict(ligne)
    match["resultat"] = json.loads(match["resultat"] or "{}")
    return match


def liste_matchs(championnat: str, tour: str = "Tous", sexe: str = "tous") -> list[dict]:
    requete = "SELECT * FROM match WHERE championnat = ?"
    params: list = [championnat]
    if tour != "Tous":
        requete += " AND tour = ?"
        params.append(tour)
    if sexe != "tous":
        requete += " AND sexe = ?"
        params.append(sexe)
    requete += " ORDER BY id_match"
    with connexion() as con:
        return [_match_depuis_ligne(l) for l in con.execute(requete, params).fetchall()]


def get_joueur(id_joueur: int) -> dict:
    with connexion() as con:
        ligne = con.execute("SELECT * FROM joueur WHERE id_joueur = ?", (id_joueur,)).fetchone()
    return dict(ligne) if ligne else {}


def get_utilisateur(id_utilisateur: int) -> dict:
    with connexion() as con:
        ligne = con.execute("SELECT * FROM utilisateur WHERE id_utilisateur = ?", (id_utilisateur,)).fetchone()
    return dict(ligne) if ligne else {}


def get_prono(id_utilisateur: int, id_match: int) -> dict:
    with connexion() as con:
        ligne = con.execute(
            "SELECT * FROM prono WHERE id_utilisateur = ? AND id_match = ?", (id_utilisateur, id_match)
        ).fetchone()
    return dict(ligne) if ligne else {}


def ligues_utilisateur(id_utilisateur: int) -> list[dict]:
    with connexion() as con:
        lignes = con.execute(
            "SELECT l.id_ligue, l.nom FROM ligue l "
            "JOIN utilisateur_ligue ul ON ul.id_ligue = l.id_ligue "
            "WHERE ul.id_utilisateur = ? ORDER BY l.nom",
            (id_utilisateur,),
        ).fetchall()
    return [dict(l) for l in lignes]


def classement(id_ligue: int = config.ID_LIGUE_GENERALE, type_classement: str = "general") -> list[tuple]:
    """Liste de (pseudo, pays, points), du meilleur au moins bon."""
    if type_classement not in _POINTS:
        raise ValueError(f"type de classement inconnu : {type_classement!r}")
    requete = f"SELECT u.pseudo, u.pays, {_POINTS[type_classement]} AS points FROM utilisateur u"
    params: list = []
    if id_ligue != config.ID_LIGUE_GENERALE:
        requete += " WHERE u.id_utilisateur IN (SELECT id_utilisateur FROM utilisateur_ligue WHERE id_ligue = ?)"
        params.append(id_ligue)
    requete += " ORDER BY points DESC, u.pseudo"
    with connexion() as con:
        return [(l["pseudo"], l["pays"], l["points"]) for l in con.execute(requete, params).fetchall()]
