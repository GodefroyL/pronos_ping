from kivy.uix.behaviors.touchripple import Color
from kivy.uix.actionbar import ColorProperty
import os

from kivymd.app import MDApp
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.properties import ObjectProperty
from kivy.uix.screenmanager import ScreenManager, FadeTransition

from sources.pages import *
from sources.session import Session
from sources.cache import Cache
from sources.synchro import FilePronos
from sources.boutons import BoutonApp
from sources.champs import ChampApp
from sources.spinners import SpinnerApp


class App(MDApp):
    name = "pronos_ping"  # nom du dossier privé de l'application (user_data_dir), où est gardée la session
    session = ObjectProperty(None)  # utilisateur connecté (voir sources/session.py), utilisable dans les .kv avec app.session
    vert = ColorProperty('#009900')
    bleu = ColorProperty("#226699")
    rouge = ColorProperty('#B02025')
    gris = ColorProperty('#757575')
    orange = ColorProperty('#FF8800')
    texte_base = ColorProperty("#FFFFFF")
    texte_sombre = ColorProperty("#676464")
    element_blanc = ColorProperty('#CCCCCC')


    def build(self):
        self.titre = "Pronos Ping"
        self.session = Session(os.path.join(self.user_data_dir, "session.json"))
    # Base locale et pronos en attente d'envoi (avant les pages, qui s'en servent)
        self.cache = Cache(os.path.join(self.user_data_dir, "cache.sqlite3"))
        self.file_pronos = FilePronos()
        self.session.bind(connecte=self.changement_de_session)
    # Liste des pages de par lesquelles l'utilisateur est passé pour pouvoir revenir en arrière
        self.historique = []

    # Chargement des composants
        Builder.load_file("kv/composants/boutons.kv")
        Builder.load_file("kv/composants/champs.kv")
        Builder.load_file("kv/composants/spinners.kv")
        Builder.load_file("kv/composants/ligne_classement.kv")
        Builder.load_file("kv/composants/matchs.kv")

    # Chargement de la base des pages
        Builder.load_file("kv/base.kv")

    # Chargement des pages
        Builder.load_file("kv/pages/connexion.kv")
        Builder.load_file("kv/pages/inscription.kv")
        Builder.load_file("kv/pages/accueil.kv")
        Builder.load_file("kv/pages/classements.kv")
        Builder.load_file("kv/pages/pronos_joueur.kv")
        Builder.load_file("kv/pages/ligues.kv")
        Builder.load_file("kv/pages/parametres.kv")
        Builder.load_file("kv/pages/regles.kv")

        sm = ScreenManager(transition=FadeTransition(duration=0.3))

        sm.add_widget(Accueil(name='accueil'))
        sm.add_widget(Connexion(name='connexion'))
        sm.add_widget(Inscription(name='inscription'))
        sm.add_widget(Ligues(name='ligues'))
        sm.add_widget(Classements(name='classements'))
        sm.add_widget(PronosJoueur(name='pronos_joueur'))
        sm.add_widget(Parametres(name='parametres'))
        sm.add_widget(Regles(name='regles'))

    # Personne de connecté : on commence par la connexion (la flèche de retour mène à l'accueil)
        if not self.session.connecte:
            sm.current = 'connexion'

        return sm

    def changement_de_session(self, session, connecte: bool):
        if connecte:  # après l'affichage en cours : la session est alors complète
            Clock.schedule_once(self.file_pronos.envoyer)
        else:
            self.cache.oublier_comptes()

    def on_start(self):
        self.file_pronos.envoyer()

    def on_pause(self):
        return True  # nécessaire sur Android pour recevoir on_resume

    def on_resume(self):
        self.file_pronos.envoyer()

    def aller(self, page: str):
        if self.root:
            self.historique.append(self.root.current)
            self.root.current = page

    def retour(self):
        if self.root and self.historique:
            self.root.current = self.historique.pop()


if __name__ == "__main__":
    from kivy.utils import platform
    if platform not in ("android", "ios"):
        Window.size = (360, 640)  # simule un téléphone quand on teste sur ordinateur
    App().run()
