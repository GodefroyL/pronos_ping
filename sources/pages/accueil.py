from kivy.clock import Clock

from sources.matchs import Matchs
from sources.donnees import liste_matchs, get_joueur
from sources.base import Base

class Accueil(Base):
    def on_enter(self):
        Clock.schedule_once(self.maj_donnee,0.1)

    def maj_donnee(self,dt=0):
        championnat = self.ids.championnat.text
        tour = self.ids.tour.text
        sexe = self.ids.sexe.text
        self.ids.matchs.clear_widgets()
        matchs = liste_matchs(championnat=championnat, tour=tour, sexe=sexe)
        for match in matchs:
            joueur_1 = get_joueur(match.get('joueur_1'))
            joueur_2 = get_joueur(match.get('joueur_2'))
            self.ids.matchs.add_widget(Matchs(
                joueur_1=joueur_1.get('nom'),
                joueur_2=joueur_2.get('nom'),
                pays_1=joueur_1.get('pays'),
                pays_2=joueur_2.get('pays'),
                nombre_de_sets=4,
                resultat=match.get('resultat')))