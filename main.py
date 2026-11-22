from kivymd.app import MDApp
from kivymd.uix.label import MDLabel
from kivy.lang import Builder
from kivymd.uix.screen import MDScreen
from kivy.core.window import Window
from kivymd.uix.button import MDIconButton
from kivy.clock import Clock
from kivymd.icon_definitions import md_icons

import os
import threading

from src.pronos_ping import bdd, config, donnee
from src.pronos_ping.api import ErreurAPI
from src.pronos_ping.accueil import Accueil
from src.pronos_ping.classement import Classements
from src.pronos_ping.compte import Connexion, Inscription


DONNEES = {
    'Champions de Montpellier': {
        '1/4 finale': {
            'f': {1: (('Wang Manyu', 'chine'),('Hina Hayata', 'japon'),{1:3,2:1,'etat': 'fini'}), 2: (('Wang Yidi','chine'), ('Chen Xingtong', 'chine'),{1:2,2:1,'etat': 'en cours'}), 3: (('Miwa Harimoto', 'japon'), ('Chen Yi', 'chine'),{1:0,2:0,'etat': 'prevu'}), 4: (('Mima Ito','japon'),('Sun Yingsha', 'chine'),{1:0,2:0,'etat': 'prevu'})},
            'h': {1: (('Sora Matsushima', 'japon'),('Lin Yun-Ju', 'taipei_chinois'),{1:3,2:2,'etat': 'fini'}), 2: (('Tomokazu Harimoto', 'japon'), ('Jang Woojin', 'coree_du_sud'),{1:0,2:0,'etat': 'prevu'}), 3: (('Hugo Calderano', 'bresil'), ('Alexis Lebrun', 'france'),{1:0,2:0,'etat': 'prevu'}), 4: (('Felix Lebrun', 'france'),('Truls Möregårdh', 'suede'),{1:0,2:0,'etat': 'prevu'})}
        }
    }
}
DONNEES_1 = {
    'Champions de Montpellier': {
        '1/4 finale': {
            'f': {1: (('Miwa Harimoto', 'japon'), ('Chen Yi', 'chine'))},
            'h': {1: (('Felix Lebrun', 'france'),('Truls Möregårdh', 'suede'))}
        }
    }
}

class App(MDApp):
    def build(self):
        self.titre = "Pronos Ping"
        self.historique = []
        Window.softinput_mode = "below_target"  # le clavier ne masque pas les champs des formulaires
        # Base SQLite locale, dans le dossier de données privé de l'app.
        bdd.configurer(os.path.join(self.user_data_dir, config.NOM_BDD))

        Builder.load_file("kv/accueil.kv")
        Builder.load_file("kv/classements.kv")
        Builder.load_file("kv/parametres.kv")
        Builder.load_file("kv/regles.kv")
        Builder.load_file("kv/connexion.kv")
        Builder.load_file("kv/inscription.kv")
        Builder.load_file("kv/ligues.kv")
        Builder.load_file("kv/matchs.kv")
        Builder.load_file("kv/ligne_classement.kv")

        return Builder.load_file("kv/interface.kv")

    def on_start(self):
        self.synchroniser()

    def synchroniser(self):
        """Synchronise avec la base distante sans bloquer l'interface (thread), puis rafraîchit l'écran affiché."""
        def tache():
            try:
                donnee.synchroniser()
                erreur = None
            except ErreurAPI as e:  # hors ligne ou erreur serveur : on garde les données locales
                erreur = e
            Clock.schedule_once(lambda dt: self._fin_synchro(erreur))

        threading.Thread(target=tache, daemon=True).start()

    def _fin_synchro(self, erreur):
        if erreur:
            print(f"Synchronisation impossible : {erreur}")
        ecran = self.root.current_screen if self.root else None
        if ecran is not None and hasattr(ecran, "rafraichir"):
            ecran.rafraichir()

    def aller(self, page: str, direction: str = "left"):
        if self.root:
            self.root.transition.direction = direction
            self.root.current = page
            self.historique.append(self.root.current)
            self.root.current = page

    def retour(self):
        if self.root and self.historique:
            self.root.current = self.historique.pop()


class Parametres(MDScreen):
    pass

class Regles(MDScreen):
    pass

class Ligues(MDScreen):
    pass

if __name__ == "__main__":
    from kivy.utils import platform
    if platform not in ("android", "ios"):
        Window.size = (360, 640)  # simule un téléphone quand on teste sur ordinateur
    App().run()
