"""Écrans de connexion et d'inscription."""

import json
import threading

from kivy.clock import Clock
from kivymd.app import MDApp
from kivymd.uix.screen import MDScreen

from src.pronos_ping import donnee, securite
from src.pronos_ping.api import ErreurAPI, ErreurReseau


class _EcranCompte(MDScreen):
    """Comportement commun : champs mot de passe masqués, appel réseau hors thread de l'interface."""

    champs_mdp: tuple = ()

    def on_leave(self, *args):
        # Le mot de passe ne reste pas dans l'interface une fois l'écran quitté.
        for id_champ in self.champs_mdp:
            self.ids[id_champ].text = ''
            self.ids[id_champ].password = True
        self.afficher_erreur('')

    def afficher_erreur(self, message: str):
        self.ids.erreur.text = message

    def basculer_mdp(self):
        """Affiche / masque les champs mot de passe."""
        masque = not self.ids[self.champs_mdp[0]].password
        for id_champ in self.champs_mdp:
            self.ids[id_champ].password = masque

    def _executer(self, tache, succes):
        self.ids.bouton.disabled = True
        self.afficher_erreur('')

        def run():
            erreur = None
            try:
                tache()
            except Exception as e:  # noqa: BLE001 - l'erreur est affichée à l'utilisateur
                erreur = e
            Clock.schedule_once(lambda dt: self._fin(erreur, succes))

        threading.Thread(target=run, daemon=True).start()

    def _fin(self, erreur, succes):
        self.ids.bouton.disabled = False
        if erreur is None:
            succes()
        elif isinstance(erreur, ErreurReseau):
            self.afficher_erreur("Serveur injoignable. Vérifie ta connexion internet.")
        elif isinstance(erreur, ErreurAPI):
            self.afficher_erreur(str(erreur))
        else:
            self.afficher_erreur("Une erreur est survenue. Réessaie.")

    def _compte_ouvert(self):
        app = MDApp.get_running_app()
        app.synchroniser()
        app.aller(page='accueil', direction='right')


class Connexion(_EcranCompte):
    champs_mdp = ('mdp',)

    def valider(self):
        identifiant = self.ids.identifiant.text.strip()
        mdp = self.ids.mdp.text  # pas de strip : les espaces font partie du mot de passe
        if not identifiant or not mdp:
            self.afficher_erreur("Renseigne ton pseudo (ou mail) et ton mot de passe.")
            return
        self._executer(lambda: donnee.connexion(identifiant, mdp), self._compte_ouvert)


class Inscription(_EcranCompte):
    champs_mdp = ('mdp', 'confirmation')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.ids.pays.values = self._liste_pays()

    @staticmethod
    def _liste_pays() -> list[str]:
        try:
            with open('images/drapeaux.json', 'r') as f:
                return sorted(json.load(f))
        except (OSError, ValueError):
            return ['france']

    def maj_aide(self):
        """Indique en direct ce qui manque au mot de passe."""
        mdp = self.ids.mdp.text
        if not mdp:
            self.ids.aide_mdp.text = f"Au moins {securite.MDP_MIN} caractères."
            return
        erreurs = securite.verifier_mdp(mdp, self.ids.pseudo.text.strip(), self.ids.mail.text.strip())
        self.ids.aide_mdp.text = erreurs[0] if erreurs else "Mot de passe valide."

    def valider(self):
        pseudo = self.ids.pseudo.text.strip()
        mail = self.ids.mail.text.strip()
        pays = self.ids.pays.text
        mdp = self.ids.mdp.text
        erreurs = securite.verifier_inscription(pseudo, mail, mdp, self.ids.confirmation.text)
        if erreurs:
            self.afficher_erreur("\n".join(erreurs))
            return
        self._executer(lambda: donnee.inscription(pseudo, mail, mdp, pays), self._compte_ouvert)
