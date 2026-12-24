"""Page d'accueil : évènements, matchs et pronos, lus et enregistrés via l'API."""

import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.properties import ObjectProperty
from kivymd.uix.label import MDLabel

from sources import api
from sources.base import Base
from sources.matchs import Matchs

TOURS = {"1/4 finale": "quarter_final", "1/2 finale": "semi_final", "Finale": "final"}
SETS_GAGNANTS = 4
DELAI_ENREGISTREMENT = 0.8  # secondes sans modification avant l'envoi d'un prono


class Accueil(Base):
    contenu_accueil = ObjectProperty(None)

    def __init__(self, **kwargs):
        self.evenements = {}     # libellé du menu -> évènement
        self.id_evenement = None
        self.liste_matchs = []
        self.pronos = {}         # id_match -> prono enregistré sur le serveur
        self.saisies = {}        # id_match -> (score_1, score_2) pas encore confirmé
        self.envois = {}         # id_match -> envoi programmé
        self.file_envoi = {}     # id_match -> prono prêt à partir
        self.envoi_en_cours = False
        self.compte = None       # pseudo auquel appartiennent les saisies
        self.widgets_matchs = {}
        self.pronos_charges = False
        super().__init__(**kwargs)

    def on_enter(self, *args):
        self.pronos, self.pronos_charges = {}, False
        pseudo = App.get_running_app().session.pseudo  # type: ignore
        if pseudo != self.compte:  # autre compte : on oublie les saisies du précédent
            for envoi in self.envois.values():
                envoi.cancel()
            self.saisies, self.envois, self.file_envoi = {}, {}, {}
            self.compte = pseudo
        self.message("")
        api.lire("evenements", self.reception_evenements, self.echec)
        self.charger_pronos()

    # --- Chargement ---

    def reception_evenements(self, evenements: list):
        noms = [e["nom"] for e in evenements]
        self.evenements = {
            (e["nom"] if noms.count(e["nom"]) == 1 else f"{e['nom']} ({e['date_debut']})"): e
            for e in evenements
        }
        spinner = self.contenu_accueil.ids.championnat
        spinner.values = list(self.evenements)
        if not self.evenements:
            spinner.text, self.id_evenement, self.liste_matchs = "Aucun évènement", None, []
            self.maj_donnee()
            return
        libelle = spinner.text if spinner.text in self.evenements else self.evenement_par_defaut()
        spinner.text = libelle
        self.choisir_championnat(libelle)

    def evenement_par_defaut(self) -> str:
        """L'évènement en cours, sinon le dernier commencé, sinon le prochain."""
        jour = datetime.date.today().isoformat()
        commences = [(n, e) for n, e in self.evenements.items() if e["date_debut"] <= jour]
        en_cours = [n for n, e in commences if e["date_fin"] >= jour]
        if en_cours:
            return en_cours[0]
        return commences[-1][0] if commences else next(iter(self.evenements))

    def choisir_championnat(self, libelle: str):
        evenement = self.evenements.get(libelle)
        if evenement is None:
            return
        identifiant = evenement["id_evenement"]
        if identifiant != self.id_evenement:
            self.id_evenement, self.liste_matchs = identifiant, []
            self.maj_donnee()

        def recus(matchs):
            if identifiant == self.id_evenement:  # ignore la réponse d'un ancien choix
                self.liste_matchs = matchs
                self.maj_donnee()

        api.lire(f"matchs?id_evenement={identifiant}", recus, self.echec)

    def charger_pronos(self):
        session = App.get_running_app().session  # type: ignore
        if not session.connecte:
            self.message("Connecte-toi pour pronostiquer.")
            return

        def recus(pronos):
            self.pronos = {p["id_match"]: p for p in pronos}
            self.pronos_charges = True
            self.maj_donnee()

        api.avec_token(session, lambda token: api.lire("pronos", recus, self.echec, token=token),
                       self.echec)

    def echec(self, message: str, statut: int | None):
        self.message(message)

    def message(self, texte: str):
        self.contenu_accueil.ids.message.text = texte

    # --- Affichage ---

    def maj_donnee(self, *args):
        """Réaffiche les matchs chargés selon le tour et le sexe choisis."""
        ids = self.contenu_accueil.ids
        tour, sexe = ids.tour.text, ids.sexe.text
        ids.matchs.clear_widgets()
        self.widgets_matchs = {}
        matchs = [m for m in self.liste_matchs
                  if (tour == "Tous" or m["tour"] == TOURS.get(tour))
                  and (sexe == "tous" or m["sexe"] == sexe)]
        if not matchs:
            ids.matchs.add_widget(MDLabel(
                text="Aucun match", halign="center", adaptive_height=True,
                theme_text_color="Custom", text_color=App.get_running_app().texte_base))  # type: ignore
        for match in matchs:
            id_match = match["id_match"]
            prono = self.pronos.get(id_match)
            enregistre = (prono["score_joueur_1"], prono["score_joueur_2"]) if prono else None
            widget = Matchs(
                joueur_1=match["joueur_1"].get("nom") or "?",
                joueur_2=match["joueur_2"].get("nom") or "?",
                pays_1=match["joueur_1"].get("pays"),
                pays_2=match["joueur_2"].get("pays"),
                nombre_de_sets=SETS_GAGNANTS,
                resultat=match["resultat"],
                prono=self.saisies.get(id_match, enregistre),
                modifiable=self.pronos_charges,
                on_prono=lambda s1, s2, i=id_match: self.saisir_prono(i, s1, s2))
            self.afficher_note(widget, prono)
            self.widgets_matchs[id_match] = widget
            ids.matchs.add_widget(widget)

    def afficher_note(self, widget: Matchs, prono: dict | None):
        """Sous « VS » : points gagnés pour un match fini, état du prono pour un match à venir."""
        if not prono:
            return
        if widget.resultat.get("etat") == "prevu":
            widget.statut("validé")
        elif prono.get("points") is not None:
            widget.statut(f"+{prono['points']} pt")

    # --- Enregistrement ---

    def saisir_prono(self, id_match: int, score_1: int, score_2: int):
        """Appelé à chaque modification ; envoie le prono quand la saisie se stabilise."""
        self.saisies[id_match] = (score_1, score_2)
        if id_match in self.envois:
            self.envois.pop(id_match).cancel()
        self.file_envoi.pop(id_match, None)
        complet = max(score_1, score_2) == SETS_GAGNANTS and score_1 != score_2
        self._statut(id_match, "..." if complet else "à finir")
        if complet:
            self.envois[id_match] = Clock.schedule_once(
                lambda dt: self.mettre_en_file(id_match, score_1, score_2), DELAI_ENREGISTREMENT)

    def mettre_en_file(self, id_match: int, score_1: int, score_2: int):
        self.envois.pop(id_match, None)
        self.file_envoi[id_match] = (score_1, score_2)
        self.envoyer_suivant()

    def envoyer_suivant(self):
        """Un seul envoi à la fois : SQLite refuse les écritures simultanées."""
        if self.envoi_en_cours or not self.file_envoi:
            return
        id_match = next(iter(self.file_envoi))
        score_1, score_2 = self.file_envoi.pop(id_match)
        session = App.get_running_app().session  # type: ignore
        self.envoi_en_cours = True

        def enregistre(pronos):
            self.envoi_en_cours = False
            self.pronos.update({p["id_match"]: p for p in pronos})
            if self.saisies.get(id_match) == (score_1, score_2):
                del self.saisies[id_match]
                self._statut(id_match, "validé")
                self.message("")
            self.envoyer_suivant()

        def refuse(message, statut):
            self.envoi_en_cours = False
            self._statut(id_match, "erreur")
            self.message(message)
            self.envoyer_suivant()

        corps = [{"id_match": id_match, "score_joueur_1": score_1, "score_joueur_2": score_2}]
        api.avec_token(
            session, lambda token: api.appeler("pronos", corps, enregistre, refuse, token=token),
            refuse)

    def _statut(self, id_match: int, texte: str):
        if id_match in self.widgets_matchs:
            self.widgets_matchs[id_match].statut(texte)
