"""Page des paramètres : affiche et modifie le compte, via l'API."""

import json

from kivy.app import App
from kivy.factory import Factory
from kivy.properties import ObjectProperty
from kivymd.uix.boxlayout import MDBoxLayout

from sources import api
from sources.base import Base
from sources.pages.connexion_inscription import FORMAT_MAIL, nom_pays, sans_accent
from sources.synchro import charger


class ParametresContenu(MDBoxLayout):
    """Contenu de la page paramètres (règle KV <ParametresContenu>)."""


class Parametres(Base):
    contenu_parametres = ObjectProperty(None)

    def on_kv_post(self, base_widget):
        with open("images/drapeaux.json", "r") as f:
            cles = list(json.load(f))
        self.cles_pays = {nom_pays(cle): cle for cle in cles}
        self.contenu_parametres = Factory.ParametresContenu()
        self.ids.contenu.add_widget(self.contenu_parametres)
        self.contenu_parametres.ids.pays.values = sorted(self.cles_pays, key=sans_accent)

    def on_pre_enter(self, *args):
        self.message("")
        self.message_mdp("")
        self.vider_mots_de_passe()
        session = App.get_running_app().session  # type: ignore
        if not session.connecte:
            self.contenu_parametres.ids.points.text = ""
            self.contenu_parametres.ids.mes_ligues.text = ""
            return
        self.afficher_compte(session.utilisateur)  # valeurs connues, avant la réponse de l'API
        self.contenu_parametres.ids.mes_ligues.text = "Mes ligues : ..."
        self._appel("utilisateur", self.reception_compte, self.echec)
        charger("ligues", 0, self.reception_ligues, self.echec, prive=True)

    # --- Appels à l'API ---

    def _appel(self, chemin: str, on_succes, on_echec, corps: dict | None = None):
        """GET si corps est None, POST sinon, avec un token à jour."""
        session = App.get_running_app().session  # type: ignore

        def refus(message, statut):
            if statut == 401:  # session expirée ou mot de passe changé ailleurs
                session.fermer()
            on_echec(message, statut)

        def envoyer(token):
            if corps is None:
                api.lire(chemin, on_succes, refus, token=token)
            else:
                api.appeler(chemin, corps, on_succes, refus, token=token)

        api.avec_token(session, envoyer, on_echec)

    # --- Affichage ---

    def afficher_compte(self, utilisateur: dict):
        ids = self.contenu_parametres.ids
        ids.pseudo.text = utilisateur.get("pseudo", "")
        ids.mail.text = utilisateur.get("mail", "")
        ids.pays.text = nom_pays(utilisateur.get("pays", ""))
        victoire = utilisateur.get("points_victoire", 0)
        score = utilisateur.get("points_score", 0)
        ids.points.text = f"Vainqueur : {victoire}   •   Score exact : {score}"

    def reception_compte(self, utilisateur: dict):
        App.get_running_app().session.maj_utilisateur(utilisateur)  # type: ignore
        self.afficher_compte(utilisateur)

    def reception_ligues(self, ligues: list):
        self.contenu_parametres.ids.mes_ligues.text = "Mes ligues : " + (", ".join(l["nom"] for l in ligues) or "aucune")

    def message(self, texte: str):
        self.contenu_parametres.ids.message.text = texte

    def message_mdp(self, texte: str):
        self.contenu_parametres.ids.message_mdp.text = texte

    def vider_mots_de_passe(self):
        for champ in ("ancien_mdp", "nouveau_mdp", "confirmation"):
            self.contenu_parametres.ids[champ].text = ""

    def echec(self, message: str, statut: int | None):
        self.contenu_parametres.ids.bouton_enregistrer.disabled = False
        self.message(message)

    def echec_mdp(self, message: str, statut: int | None):
        self.contenu_parametres.ids.bouton_mdp.disabled = False
        self.message_mdp(message)

    # --- Actions ---

    def enregistrer(self):
        ids = self.contenu_parametres.ids
        pseudo = ids.pseudo.text.strip()
        mail = ids.mail.text.strip().lower()
        pays = self.cles_pays.get(ids.pays.text)
        if not pseudo or not mail:
            self.message("Le pseudo et le mail sont obligatoires.")
            return
        if not FORMAT_MAIL.match(mail):
            self.message("L'adresse mail n'est pas valide.")
            return
        corps = {"pseudo": pseudo, "mail": mail}
        if pays:  # pays inconnu de la liste : on ne le modifie pas
            corps["pays"] = pays
        ids.bouton_enregistrer.disabled = True  # évite le double envoi

        def enregistre(utilisateur):
            ids.bouton_enregistrer.disabled = False
            App.get_running_app().cache.perimer("utilisateurs")  # type: ignore  # pseudo, pays
            self.reception_compte(utilisateur)
            self.message("Modifications enregistrées.")

        self._appel("utilisateur", enregistre, self.echec, corps=corps)

    def changer_mot_de_passe(self):
        ids = self.contenu_parametres.ids
        ancien, nouveau = ids.ancien_mdp.text, ids.nouveau_mdp.text
        if not ancien or not nouveau:
            self.message_mdp("Remplis tous les champs.")
            return
        if nouveau != ids.confirmation.text:
            self.message_mdp("Les mots de passe ne correspondent pas.")
            return
        ids.bouton_mdp.disabled = True

        def change(reponse):
            ids.bouton_mdp.disabled = False
            App.get_running_app().session.ouvrir(reponse)  # type: ignore  # nouveaux tokens
            self.vider_mots_de_passe()
            self.message_mdp("Mot de passe modifié.")

        self._appel("utilisateur/mot-de-passe", change, self.echec_mdp,
                    corps={"ancien_mdp": ancien, "nouveau_mdp": nouveau})

    def changer_de_compte(self):
        """Déconnecte l'utilisateur connecté, puis ouvre la page de connexion (aussi s'il n'y a personne de connecté)."""
        app = App.get_running_app()
        if app.session.connecte:
            app.session.fermer()
        app.aller(page='connexion')
