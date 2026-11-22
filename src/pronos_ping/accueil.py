from kivymd.uix.screen import MDScreen
from kivy.clock import Clock

from src.pronos_ping.matchs import Matchs
from src.pronos_ping.donnee import liste_matchs, get_joueur, get_prono


class Accueil(MDScreen):
    def on_enter(self):
        Clock.schedule_once(self.maj_donnee,0.1)

    def rafraichir(self):
        """Appelé après une synchronisation."""
        self.maj_donnee()

    def maj_donnee(self,dt=0):
        championnat = self.ids.championnat.text
        tour = self.ids.tour.text
        sexe = self.ids.sexe.text
        self.ids.matchs.clear_widgets()
        matchs = liste_matchs(championnat=championnat, tour=tour, sexe=sexe)
        for match in matchs:
            joueur_1 = get_joueur(match.get('id_joueur_1'))
            joueur_2 = get_joueur(match.get('id_joueur_2'))
            self.ids.matchs.add_widget(Matchs(
                joueur_1=joueur_1.get('nom'),
                joueur_2=joueur_2.get('nom'),
                pays_1=joueur_1.get('pays'),
                pays_2=joueur_2.get('pays'),
                nombre_de_sets=4,
                resultat=match.get('resultat'),
                id_match=match.get('id_match'),
                prono=get_prono(match.get('id_match'))))
