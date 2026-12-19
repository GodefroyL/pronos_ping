from kivymd.app import MDApp
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.uix.screenmanager import ScreenManager, FadeTransition

from sources.pages import *


class App(MDApp):
    def build(self):
        self.titre = "Pronos Ping"
    # Liste des pages de par lesquelles l'utilisateur est passé pour pouvoir revenir en arrière
        self.historique = []

    # Chargement des composants
        Builder.load_file("kv/composants/ligne_classement.kv")
        Builder.load_file("kv/composants/matchs.kv")

    # Chargement de la base des pages
        Builder.load_file("kv/base.kv")

    # Chargement des pages
        Builder.load_file("kv/pages/connexion.kv")
        Builder.load_file("kv/pages/inscription.kv")
        Builder.load_file("kv/pages/accueil.kv")
        Builder.load_file("kv/pages/classements.kv")
        Builder.load_file("kv/pages/ligues.kv")
        Builder.load_file("kv/pages/parametres.kv")
        Builder.load_file("kv/pages/regles.kv")

        sm = ScreenManager(transition=FadeTransition(duration=0.3))

        sm.add_widget(Accueil(name='accueil'))
        sm.add_widget(Connexion(name='connexion'))
        sm.add_widget(Inscription(name='inscription'))
        sm.add_widget(Ligues(name='ligues'))
        sm.add_widget(Classements(name='classements', id_utilisateur=1))
        sm.add_widget(Parametres(name='parametres'))
        sm.add_widget(Regles(name='regles'))

        return sm

    def aller(self, page: str, direction: str = "left"):
        if self.root:
            self.historique.append(self.root.current)
            self.root.transition.direction = direction
            self.root.current = page

    def retour(self):
        if self.root and self.historique:
            self.root.current = self.historique.pop()


if __name__ == "__main__":
    from kivy.utils import platform
    if platform not in ("android", "ios"):
        Window.size = (360, 640)  # simule un téléphone quand on teste sur ordinateur
    App().run()
