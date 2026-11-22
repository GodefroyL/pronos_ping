"""Tests de la couche données : SQLite locale + synchronisation avec un faux serveur HTTP.

Lancement (depuis la racine du dépôt) : python -m unittest discover tests
"""

import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from src.pronos_ping import api, bdd, config, donnee, securite

TOKEN = "abc123"


class EtatServeur:
    def __init__(self):
        self.pronos = {}  # id_match -> prono
        self.pronos_recus = []
        self.token_valide = True


ETAT = EtatServeur()


class FauxServeur(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _repondre(self, code, contenu):
        corps = json.dumps(contenu).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _authentifie(self):
        ok = ETAT.token_valide and self.headers.get("Authorization") == f"Token {TOKEN}"
        if not ok:
            self._repondre(401, {"detail": "Jeton invalide"})
        return ok

    def do_GET(self):
        chemin = self.path
        if chemin == "/api/joueurs/":
            self._repondre(200, [{"id_joueur": 1, "nom": "Miwa Harimoto", "pays": "japon"},
                                 {"id_joueur": 2, "nom": "Chen Yi", "pays": "chine"}])
        elif chemin == "/api/matchs/":
            self._repondre(200, {"results": [{"id_match": 1, "championnat": "WTT Finals", "tour": "1/4 finale",
                                              "sexe": "f", "id_joueur_1": 1, "id_joueur_2": 2,
                                              "resultat": {"1": 0, "2": 0, "etat": "prevu"}}], "next": None})
        elif chemin == "/api/utilisateurs/":
            self._repondre(200, [{"id_utilisateur": 7, "pseudo": "godefroy", "pays": "france",
                                  "points_victoire": 3, "points_score": 1},
                                 {"id_utilisateur": 8, "pseudo": "ami", "pays": "japon",
                                  "points_victoire": 5, "points_score": 0}])
        elif chemin == "/api/ligues/" and self._authentifie():
            self._repondre(200, [{"id_ligue": 1, "nom": "Famille", "utilisateurs": [7]}])
        elif chemin == "/api/pronos/" and self._authentifie():
            self._repondre(200, list(ETAT.pronos.values()))
        elif chemin not in ("/api/ligues/", "/api/pronos/"):
            self._repondre(404, {"detail": "introuvable"})

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/auth/connexion/":
            if corps == {"identifiant": "godefroy", "mdp": "secret"}:
                self._repondre(200, {"token": TOKEN, "utilisateur": {
                    "id_utilisateur": 7, "pseudo": "godefroy", "pays": "france", "mail": "g@example.org",
                    "points_victoire": 3, "points_score": 1}})
            else:
                self._repondre(400, {"detail": "Identifiants incorrects"})
        elif self.path == "/api/pronos/" and self._authentifie():
            ETAT.pronos_recus.append(corps)
            reponse = []
            for p in corps:
                complet = {"id_prono": 100 + p["id_match"], "id_utilisateur": 7,
                           "reussi_victoire": None, "reussi_score": None, **p}
                ETAT.pronos[p["id_match"]] = complet
                reponse.append(complet)
            self._repondre(200, reponse)


class TestSynchro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.serveur = HTTPServer(("127.0.0.1", 0), FauxServeur)
        threading.Thread(target=cls.serveur.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.serveur.server_port}/api"

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        bdd.configurer(os.path.join(self.dossier.name, "test.sqlite3"))
        config.API_URL = self.url
        ETAT.__init__()

    def tearDown(self):
        self.dossier.cleanup()

    def test_synchro_sans_connexion(self):
        donnee.synchroniser()
        self.assertEqual(len(donnee.liste_matchs("WTT Finals", "1/4 finale", "f")), 1)
        self.assertEqual(donnee.liste_matchs("WTT Finals", "Finale"), [])
        self.assertEqual(donnee.liste_matchs("WTT Finals", "Tous", "h"), [])
        match = donnee.liste_matchs("WTT Finals")[0]
        self.assertEqual(match["resultat"]["etat"], "prevu")
        self.assertEqual(donnee.get_joueur(match["id_joueur_2"])["nom"], "Chen Yi")
        self.assertEqual([c[0] for c in donnee.classement()], ["ami", "godefroy"])  # 5 pts > 4 pts
        self.assertEqual(donnee.classement(type_classement="score")[0][0], "godefroy")
        self.assertFalse(donnee.enregistrer_prono(1, 3, 1))  # personne de connecté

    def test_connexion_pronos_et_synchro(self):
        with self.assertRaises(api.ErreurAPI):
            donnee.connexion("godefroy", "mauvais")
        self.assertEqual(donnee.connexion("godefroy", "secret")["pseudo"], "godefroy")
        self.assertEqual(donnee.utilisateur_courant()["mail"], "g@example.org")

        donnee.synchroniser()
        self.assertEqual([l["nom"] for l in donnee.mes_ligues()], ["Famille"])
        self.assertEqual([c[0] for c in donnee.classement(id_ligue=1)], ["godefroy"])

        # Pari saisi hors ligne puis modifié : un seul envoi, avec la dernière valeur.
        self.assertTrue(donnee.enregistrer_prono(1, 3, 1))
        self.assertTrue(donnee.enregistrer_prono(1, 3, 2))
        self.assertEqual(donnee.get_prono(1)["score_joueur_2"], 2)
        resume = donnee.synchroniser()
        self.assertEqual(resume["pronos_envoyes"], 1)
        self.assertEqual(ETAT.pronos_recus, [[{"id_match": 1, "score_joueur_1": 3, "score_joueur_2": 2}]])
        prono = donnee.get_prono(1)
        self.assertEqual((prono["id_prono"], prono["synchronise"]), (101, 1))

        # Rien de nouveau : plus d'envoi.
        self.assertEqual(donnee.synchroniser()["pronos_envoyes"], 0)

        # Un prono local en attente n'est pas écrasé par la version du serveur.
        donnee.enregistrer_prono(1, 4, 0)
        ETAT.pronos[1]["score_joueur_1"] = 0
        ETAT.token_valide = True
        bdd.upsert_pronos_serveur(list(ETAT.pronos.values()))
        self.assertEqual(donnee.get_prono(1)["score_joueur_1"], 4)

    def test_session_expiree(self):
        donnee.connexion("godefroy", "secret")
        ETAT.token_valide = False
        resume = donnee.synchroniser()
        self.assertTrue(resume["session_expiree"])
        self.assertIsNone(donnee.id_utilisateur_courant())

    def test_serveur_injoignable(self):
        donnee.synchroniser()
        config.API_URL = "http://127.0.0.1:9/api"  # port fermé
        with self.assertRaises(api.ErreurReseau):
            donnee.synchroniser()
        # Les données locales restent disponibles hors ligne.
        self.assertEqual(len(donnee.liste_matchs("WTT Finals")), 1)

    def test_type_classement_inconnu(self):
        with self.assertRaises(ValueError):
            donnee.classement(type_classement="n'importe quoi")


    def test_refuse_http_non_local(self):
        config.API_URL = "http://exemple.org/api"
        with self.assertRaises(api.ErreurAPI) as cm:
            api.connexion("godefroy", "secret")
        self.assertIn("HTTPS", str(cm.exception))
        with self.assertRaises(api.ErreurAPI):
            api._appeler("GET", "pronos/", token="abc")
        config.API_URL = "https://exemple.org/api"
        api._verifier_transport()  # HTTPS : accepté


class TestSecurite(unittest.TestCase):
    def test_mdp(self):
        self.assertTrue(securite.verifier_mdp("court"))
        self.assertTrue(securite.verifier_mdp("azertyuiop"))  # courant
        self.assertTrue(securite.verifier_mdp("aaaaaaaaaaaa"))  # répétitif
        self.assertTrue(securite.verifier_mdp("godefroy-2026", pseudo="Godefroy"))
        self.assertTrue(securite.verifier_mdp("x" * 129))
        self.assertEqual(securite.verifier_mdp("Raquette&filet-42"), [])
        self.assertEqual(securite.verifier_mdp("  des espaces ok  "), [])

    def test_inscription(self):
        ok = ("godefroy", "g@example.org", "Raquette&filet-42", "Raquette&filet-42")
        self.assertEqual(securite.verifier_inscription(*ok), [])
        self.assertTrue(securite.verifier_inscription("go", ok[1], ok[2], ok[3]))
        self.assertTrue(securite.verifier_inscription("a b c", ok[1], ok[2], ok[3]))
        self.assertTrue(securite.verifier_inscription(ok[0], "pas-un-mail", ok[2], ok[3]))
        self.assertTrue(securite.verifier_inscription(ok[0], ok[1], ok[2], "autre-chose-42"))


if __name__ == "__main__":
    unittest.main()
