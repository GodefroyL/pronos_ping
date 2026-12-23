"""Pages de connexion et d'inscription, via l'API (voir sources/api.py)"""

import json
import re
import unicodedata

from kivy.app import App
from kivy.properties import ListProperty
from kivymd.uix.screen import MDScreen

from sources import api

COULEUR_ERREUR = (0.75, 0.1, 0.1, 1)
COULEUR_INFO = (0.3, 0.3, 0.3, 1)
FORMAT_MAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Nom affiché pour les clés de images/drapeaux.json qui demandent des accents ou des majuscules
# (les autres sont déduites de la clé : "pologne" -> "Pologne", "hong_kong" -> "Hong kong").
NOMS_PAYS = {
    "algerie": "Algérie", "bresil": "Brésil", "coree_du_sud": "Corée du Sud", "egypte": "Égypte",
    "etats_unis": "États-Unis", "hong_kong": "Hong Kong", "pays_bas": "Pays-Bas",
    "pays_de_galles": "Pays de Galles", "porto_rico": "Porto Rico",
    "republique_tcheque": "République tchèque", "slovenie": "Slovénie", "suede": "Suède",
    "taipei_chinois": "Taipei chinois", "thailande": "Thaïlande",
}


def nom_pays(cle: str) -> str:
    return NOMS_PAYS.get(cle, cle.replace("_", " ").capitalize())


def sans_accent(texte: str) -> str:
    """Pour trier la liste des pays sans que « États-Unis » passe après « Ukraine »."""
    return unicodedata.normalize("NFD", texte).encode("ascii", "ignore").decode().lower()


class PageCompte(MDScreen):
    """Ce que partagent connexion et inscription : message sous le formulaire et bouton bloqué pendant l'appel."""

    def on_pre_enter(self, *args):
        self.afficher_message("")
        self.vider_mots_de_passe()

    def vider_mots_de_passe(self):
        for id_champ in ("mdp", "confirmation"):
            if id_champ in self.ids:
                self.ids[id_champ].text = ""

    def afficher_message(self, texte: str, erreur: bool = True):
        self.ids.message.text = texte
        self.ids.message.text_color = COULEUR_ERREUR if erreur else COULEUR_INFO

    def en_attente(self, attente: bool, texte: str = ""):
        self.ids.bouton.disabled = attente
        if attente:
            self.afficher_message(texte, erreur=False)

    def echec(self, message: str, statut: int | None):
        self.en_attente(False)
        self.afficher_message(message)

    def reussite(self, reponse: dict):
        """Connecté : on garde la session et on va à l'accueil."""
        self.en_attente(False)
        App.get_running_app().session.ouvrir(reponse) # type: ignore
        self.afficher_message("")
        self.vider_mots_de_passe()
        App.get_running_app().aller(page="accueil") # type: ignore


class Connexion(PageCompte):
    def se_connecter(self):
        identifiant = self.ids.identifiant.text.strip()
        mdp = self.ids.mdp.text
        if not identifiant or not mdp:
            self.afficher_message("Renseigne ton pseudo (ou ton mail) et ton mot de passe.")
            return
        self.en_attente(True, "Connexion...")
        api.connexion(identifiant, mdp, self.reussite, self.echec)


class Inscription(PageCompte):
    # Libellés affichés dans la liste des pays ; l'API reçoit la clé de images/drapeaux.json
    # (celle que l'application utilise ensuite pour afficher le drapeau).
    noms_pays = ListProperty()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with open("images/drapeaux.json", "r") as f:
            cles = list(json.load(f))
        self.cles_pays = {nom_pays(cle): cle for cle in cles}
        self.noms_pays = sorted(self.cles_pays, key=sans_accent)

    def on_pre_enter(self, *args):
        super().on_pre_enter(*args)
        self.ids.pays.text = "Choisis ton pays"

    def s_inscrire(self):
        pseudo = self.ids.pseudo.text.strip()
        mail = self.ids.mail.text.strip().lower()
        mdp = self.ids.mdp.text
        pays = self.cles_pays.get(self.ids.pays.text)

        if not pseudo or not mail or not mdp:
            self.afficher_message("Remplis tous les champs.")
        elif not FORMAT_MAIL.match(mail):
            self.afficher_message("L'adresse mail n'est pas valide.")
        elif mdp != self.ids.confirmation.text:
            self.afficher_message("Les mots de passe ne correspondent pas.")
        elif pays is None:
            self.afficher_message("Choisis ton pays dans la liste.")
        else:
            self.en_attente(True, "Création du compte...")
            api.inscription(pseudo, mail, mdp, pays, self.reussite, self.echec)
