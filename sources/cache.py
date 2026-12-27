"""Base locale SQLite : copie des réponses de l'API et pronos à envoyer.

Fichier dans le dossier privé de l'application (user_data_dir). `compte` vaut
l'id de l'utilisateur pour les données privées, 0 pour les données publiques.
"""

import json
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS cache (
    cle      TEXT    NOT NULL,
    compte   INTEGER NOT NULL,
    donnees  TEXT    NOT NULL,
    maj      REAL    NOT NULL,
    PRIMARY KEY (cle, compte)
);
CREATE TABLE IF NOT EXISTS prono_en_attente (
    compte    INTEGER NOT NULL,
    id_match  INTEGER NOT NULL,
    score_1   INTEGER NOT NULL,
    score_2   INTEGER NOT NULL,
    base_1    INTEGER,
    base_2    INTEGER,
    saisi_le  REAL    NOT NULL,
    refus     TEXT,
    PRIMARY KEY (compte, id_match)
);
"""


class Cache:
    def __init__(self, chemin: str) -> None:
        self.base = sqlite3.connect(chemin)
        self.base.row_factory = sqlite3.Row
        with self.base:
            self.base.executescript(SCHEMA)

    def _ecrire(self, requete: str, valeurs: tuple = ()) -> None:
        with self.base:
            self.base.execute(requete, valeurs)

    # --- Copie des réponses de l'API ---

    def lire(self, cle: str, compte: int = 0):
        """(données, date de réception) ou None."""
        ligne = self.base.execute(
            "SELECT donnees, maj FROM cache WHERE cle = ? AND compte = ?", (cle, compte)).fetchone()
        return (json.loads(ligne["donnees"]), ligne["maj"]) if ligne else None

    def ecrire(self, cle: str, compte: int, donnees) -> None:
        self._ecrire("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?)",
                     (cle, compte, json.dumps(donnees), time.time()))

    def perimer(self, *cles: str) -> None:
        """Les données restent affichables mais seront redemandées."""
        for cle in cles:
            self._ecrire("UPDATE cache SET maj = 0 WHERE cle = ?", (cle,))

    def oublier_comptes(self) -> None:
        """Déconnexion : efface les données privées. Les pronos en attente sont gardés."""
        self._ecrire("DELETE FROM cache WHERE compte != 0")

    # --- Pronos à envoyer ---

    def noter(self, compte: int, id_match: int, score_1: int, score_2: int, base) -> None:
        """`base` : prono connu du serveur (score_1, score_2) ou None. Gardé si déjà en attente."""
        base_1, base_2 = base or (None, None)
        self._ecrire(
            """INSERT INTO prono_en_attente VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
               ON CONFLICT (compte, id_match) DO UPDATE SET
                   score_1 = excluded.score_1, score_2 = excluded.score_2,
                   base_1 = CASE WHEN refus IS NULL THEN base_1 ELSE excluded.base_1 END,
                   base_2 = CASE WHEN refus IS NULL THEN base_2 ELSE excluded.base_2 END,
                   saisi_le = excluded.saisi_le, refus = NULL""",
            (compte, id_match, score_1, score_2, base_1, base_2, time.time()))

    def attentes(self, compte: int) -> dict:
        """id_match -> ligne (y compris les pronos refusés)."""
        lignes = self.base.execute(
            "SELECT * FROM prono_en_attente WHERE compte = ? ORDER BY saisi_le", (compte,))
        return {ligne["id_match"]: dict(ligne) for ligne in lignes}

    def a_envoyer(self, compte: int) -> list:
        return [l for l in self.attentes(compte).values() if l["refus"] is None]

    def retirer(self, compte: int, id_match: int) -> None:
        self._ecrire("DELETE FROM prono_en_attente WHERE compte = ? AND id_match = ?", (compte, id_match))

    def envoye(self, compte: int, id_match: int, score_1: int, score_2: int) -> None:
        """Retire le prono, sauf s'il a été modifié pendant l'envoi."""
        ligne = self.attentes(compte).get(id_match)
        if ligne is None:
            return
        if (ligne["score_1"], ligne["score_2"]) == (score_1, score_2):
            self.retirer(compte, id_match)
        else:
            self._ecrire("UPDATE prono_en_attente SET base_1 = ?, base_2 = ? "
                         "WHERE compte = ? AND id_match = ?", (score_1, score_2, compte, id_match))

    def refuser(self, compte: int, id_match: int, score_1: int, score_2: int, message: str) -> None:
        self._ecrire("UPDATE prono_en_attente SET refus = ? WHERE compte = ? AND id_match = ? "
                     "AND score_1 = ? AND score_2 = ?", (message, compte, id_match, score_1, score_2))
