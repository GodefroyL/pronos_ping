from kivy.clock import Clock
from kivy.properties import ObjectProperty

from sources.matchs import Matchs
from sources.donnees import liste_matchs, get_joueur
from sources.base import Base

class Accueil(Base):
    contenu_accueil = ObjectProperty(None)

    def on_enter(self):
        Clock.schedule_once(self.maj_donnee,0.1)

    def maj_donnee(self,dt=0):
        contenu = self.contenu_accueil
        championnat = contenu.ids.championnat.text
        tour = contenu.ids.tour.text
        sexe = contenu.ids.sexe.text
        contenu.ids.matchs.clear_widgets()
        matchs = liste_matchs(championnat=championnat, tour=tour, sexe=sexe)
        for match in matchs:
            joueur_1 = get_joueur(match.get('joueur_1'))
            joueur_2 = get_joueur(match.get('joueur_2'))
            contenu.ids.matchs.add_widget(Matchs(
                joueur_1=joueur_1.get('nom'),
                joueur_2=joueur_2.get('nom'),
                pays_1=joueur_1.get('pays'),
                pays_2=joueur_2.get('pays'),
                nombre_de_sets=4,
                resultat=match.get('resultat')))
