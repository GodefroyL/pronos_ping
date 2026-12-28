"""Pronos d'un joueur, ouverts depuis le classement (lecture seule).

L'API ne renvoie que les pronos des matchs fermés.
"""

from kivy.app import App
from kivy.properties import ObjectProperty
from kivymd.uix.label import MDLabel

from sources.base import Base
from sources.matchs import Matchs
from sources.pages.accueil import SETS_GAGNANTS
from sources.synchro import charger

DUREE = 60  # secondes avant de redemander les pronos à l'API

TOURS = ["1/4 finale", "1/2 finale", "finale"]  # du plus ancien au plus récent
def evenement_de(ligne: dict) -> dict:
    # repli pour une copie locale enregistrée avant l'ajout de "evenement"
    nom = ligne["match"]["championnat"]
    return ligne.get("evenement") or {"id_evenement": nom, "nom": nom, "date_debut": ""}


class PronosJoueur(Base):
    contenu_pronos = ObjectProperty(None)

    def __init__(self, **kwargs):
        self.id_joueur = None
        self.pseudo = ""
        self.lignes = []
        self.evenements = {}    # libellé du menu -> id de l'évènement
        self.a_choisi = False   # l'utilisateur a touché à un menu
        self.remplissage = False
        super().__init__(**kwargs)

    def choisir(self, id_joueur: int, pseudo: str) -> None:
        self.id_joueur, self.pseudo = id_joueur, pseudo

    def on_enter(self, *args) -> None:
        ids = self.contenu_pronos.ids
        ids.titre.text = f"Pronos de {self.pseudo}"
        ids.matchs.clear_widgets()
        self.lignes, self.a_choisi = [], False
        self.remplir_menus()
        if not App.get_running_app().session.connecte:  # type: ignore
            self.message("Connecte-toi pour voir les pronos.")
            return
        self.message("Chargement ...")
        id_joueur = self.id_joueur

        def recus(lignes):
            if id_joueur == self.id_joueur:  # ignore la réponse d'un joueur précédent
                self.afficher(lignes)

        def echec(message, statut):
            if id_joueur != self.id_joueur:
                return
            if statut is None:
                message = ("Hors connexion : dernières données enregistrées sur l'appareil."
                           if self.contenu_pronos.ids.matchs.children else "Hors connexion.")
            self.message(message)

        charger(f"utilisateurs/{id_joueur}/pronos", DUREE, recus, echec, prive=True)

    def message(self, texte: str) -> None:
        self.contenu_pronos.ids.message.text = texte

    def afficher(self, lignes: list) -> None:
        self.message("")
        self.lignes = lignes
        self.remplir_menus()
        self.dessiner()

    def remplir_menus(self) -> None:
        """Liste les évènements du joueur ; sans choix de l'utilisateur, prend le plus récent."""
        evenements = {e["id_evenement"]: e for e in map(evenement_de, self.lignes)}
        noms = [e["nom"] for e in evenements.values()]
        self.evenements = {
            (e["nom"] if noms.count(e["nom"]) == 1 else f"{e['nom']} ({e['date_debut']})"): i
            for i, e in evenements.items()  # l'API les donne du plus récent au plus ancien
        }
        ids = self.contenu_pronos.ids
        self.remplissage = True  # ces changements ne viennent pas de l'utilisateur
        ids.championnat.values = list(self.evenements)
        if not self.a_choisi or ids.championnat.text not in self.evenements:
            ids.championnat.text = next(iter(self.evenements), "")
            ids.tour.text = self.dernier_tour()
            ids.sexe.text = "tous"
        self.remplissage = False

    def lignes_evenement(self) -> list:
        identifiant = self.evenements.get(self.contenu_pronos.ids.championnat.text)
        return [l for l in self.lignes if evenement_de(l)["id_evenement"] == identifiant]

    def dernier_tour(self) -> str:
        """Le tour le plus avancé de l'évènement choisi qui a un prono visible."""
        tours = {l["match"]["tour"] for l in self.lignes_evenement()}
        return next((t for t in reversed(TOURS) if t in tours), "Tous")

    def choisir_championnat(self) -> None:
        if self.remplissage:
            return
        self.remplissage = True
        self.contenu_pronos.ids.tour.text = self.dernier_tour()
        self.remplissage = False
        self.filtrer()

    def filtrer(self) -> None:
        """Choix d'un menu par l'utilisateur."""
        if self.remplissage:
            return
        self.a_choisi = True
        self.dessiner()

    def dessiner(self) -> None:
        ids = self.contenu_pronos.ids
        tour, sexe = ids.tour.text, ids.sexe.text
        lignes = [l for l in self.lignes_evenement()
                  if (tour == "Tous" or l["match"]["tour"] == tour)
                  and (sexe == "tous" or l["match"]["sexe"] == sexe)]
        ids.matchs.clear_widgets()
        if not self.lignes:
            self.message("Aucun prono visible pour l'instant.")
            return
        self.message("" if lignes else "Aucun prono pour ce choix.")
        for ligne in lignes:
            match, prono = ligne["match"], ligne["prono"]
            widget = Matchs(
                joueur_1=match["joueur_1"].get("nom") or "?",
                joueur_2=match["joueur_2"].get("nom") or "?",
                pays_1=match["joueur_1"].get("pays"),
                pays_2=match["joueur_2"].get("pays"),
                nombre_de_sets=SETS_GAGNANTS,
                resultat=match["resultat"],
                prono=(prono["score_joueur_1"], prono["score_joueur_2"]),
                lecture_seule=True)
            if prono.get("points") is not None:
                widget.statut(f"+{prono['points']} pt")
            elif match["resultat"].get("etat") == "prevu":
                widget.statut("fermé")
            ids.matchs.add_widget(widget)
