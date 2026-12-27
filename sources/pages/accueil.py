"""Page d'accueil : évènements, matchs et pronos.

Affichés depuis la base locale puis actualisés par l'API. Un prono complet est
noté sur l'appareil, puis envoyé (voir sources/synchro.py).
"""

import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.properties import ObjectProperty
from kivymd.uix.label import MDLabel

from sources import api
from sources.base import Base
from sources.matchs import Matchs
from sources.synchro import charger, compte_courant

SETS_GAGNANTS = 4
DELAI_ENREGISTREMENT = 1  # secondes sans modification avant l'envoi d'un prono

# durées avant de redemander les données à l'API (secondes)
DUREE_EVENEMENTS = 24 * 3600
DUREE_MATCHS_EN_COURS = 5 * 60
DUREE_MATCHS = 24 * 3600
DUREE_PRONOS = 60


def passe(date_iso: str | None) -> bool:
    return bool(date_iso) and datetime.datetime.fromisoformat(date_iso) <= datetime.datetime.now(datetime.timezone.utc)


class Accueil(Base):
    contenu_accueil = ObjectProperty(None)

    def __init__(self, **kwargs):
        self.evenements = {}     # libellé du menu -> évènement
        self.id_evenement = None
        self.liste_matchs = []
        self.pronos = {}         # id_match -> prono enregistré sur le serveur
        self.saisies = {}        # id_match -> (score_1, score_2) pas encore complet
        self.envoi = None        # envoi programmé
        self.compte = None       # compte auquel appartiennent les saisies
        self.widgets_matchs = {}
        self.pronos_charges = False
        self.alerte = ""         # prono refusé ou modifié ailleurs, à garder à l'écran
        self.affichage = None    # ce qui est à l'écran, pour ne redessiner qu'en cas de changement
        super().__init__(**kwargs)
        App.get_running_app().file_pronos.bind(on_prono=self.retour_envoi)  # type: ignore

    def on_enter(self, *args):
        self.pronos, self.pronos_charges = {}, False
        compte = compte_courant()
        if compte != self.compte:  # autre compte : on oublie les saisies du précédent
            self.saisies = {}
            self.compte = compte
        self.alerte = ""
        self.message("")
        charger("evenements", DUREE_EVENEMENTS, self.reception_evenements, self.echec)
        self.charger_pronos()
        self.maj_donnee()
        App.get_running_app().file_pronos.envoyer()  # type: ignore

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

        def duree(matchs):
            jour = datetime.date.today().isoformat()
            en_cours = evenement["date_debut"] <= jour <= evenement["date_fin"]
            # un match commencé sans résultat final est à surveiller
            attendu = any(passe(m.get("date_heure_debut")) and m["resultat"].get("etat") != "fini"
                          for m in matchs)
            return DUREE_MATCHS_EN_COURS if en_cours or attendu else DUREE_MATCHS

        charger(f"matchs?id_evenement={identifiant}", duree, recus, self.echec)

    def charger_pronos(self):
        session = App.get_running_app().session  # type: ignore
        if not session.connecte:
            self.message("Connecte-toi pour pronostiquer.")
            return

        def recus(pronos):
            self.pronos = {p["id_match"]: p for p in pronos}
            self.pronos_charges = True
            self.message(self.alerte)
            self.maj_donnee()

        def echec(message, statut):
            # sans réseau, on peut quand même noter un prono
            if statut is None:
                self.pronos_charges = True
                self.maj_donnee()
            self.echec(message, statut)

        if not App.get_running_app().cache.lire("pronos", self.compte):  # type: ignore
            self.message("Chargement ...")
        charger("pronos", DUREE_PRONOS, recus, echec, prive=True)

    def echec(self, message: str, statut: int | None):
        if statut is None:
            message = "Hors connexion : dernières données enregistrées sur l'appareil."
        self.message(message)

    def message(self, texte: str):
        self.contenu_accueil.ids.message.text = texte

    # --- Affichage ---

    def maj_donnee(self, *args):
        """Réaffiche les matchs chargés selon le tour et le sexe choisis, s'ils ont changé."""
        ids = self.contenu_accueil.ids
        tour, sexe = ids.tour.text, ids.sexe.text
        matchs = [m for m in self.liste_matchs
                  if (tour == "Tous" or m["tour"] == tour)
                  and (sexe == "tous" or m["sexe"] == sexe)]
        attentes = App.get_running_app().cache.attentes(compte_courant())  # type: ignore
        fermes = [passe(m.get("fermeture_pronos")) for m in matchs]
        affichage = repr((matchs, fermes, self.pronos, attentes, self.saisies, self.pronos_charges))
        if affichage == self.affichage:
            return
        self.affichage = affichage

        ids.matchs.clear_widgets()
        self.widgets_matchs = {}
        if not matchs:
            ids.matchs.add_widget(MDLabel(
                text="Aucun match", halign="center", adaptive_height=True,
                theme_text_color="Custom", text_color=App.get_running_app().texte_base))  # type: ignore
        for match, ferme in zip(matchs, fermes):
            id_match = match["id_match"]
            prono = self.pronos.get(id_match)
            attente = attentes.get(id_match)
            enregistre = (prono["score_joueur_1"], prono["score_joueur_2"]) if prono else None
            if attente and attente["refus"] is None:
                enregistre = (attente["score_1"], attente["score_2"])
            resultat = match["resultat"]
            if resultat.get("etat") == "prevu" and passe(match.get("date_heure_debut")):
                resultat = {**resultat, "etat": "en cours"}  # la copie locale a vieilli
            widget = Matchs(
                joueur_1=match["joueur_1"].get("nom") or "?",
                joueur_2=match["joueur_2"].get("nom") or "?",
                pays_1=match["joueur_1"].get("pays"),
                pays_2=match["joueur_2"].get("pays"),
                nombre_de_sets=SETS_GAGNANTS,
                resultat=resultat,
                prono=self.saisies.get(id_match, enregistre),
                modifiable=(self.pronos_charges and bool(self.compte) and not ferme
                            and match.get("pronos_ouverts", True)),
                on_prono=lambda s1, s2, i=id_match: self.saisir_prono(i, s1, s2))
            self.afficher_note(widget, prono)
            if id_match in self.saisies:
                widget.statut("à finir")
            elif attente:
                widget.statut("refusé" if attente["refus"] else "en attente")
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
        """Appelé à chaque modification : note le prono complet, envoyé quand la saisie se stabilise."""
        if self.envoi:
            self.envoi.cancel()
        cache = App.get_running_app().cache  # type: ignore
        file = App.get_running_app().file_pronos  # type: ignore
        if max(score_1, score_2) == SETS_GAGNANTS and score_1 != score_2:
            self.saisies.pop(id_match, None)
            prono = self.pronos.get(id_match)
            base = (prono["score_joueur_1"], prono["score_joueur_2"]) if prono else None
            cache.noter(self.compte, id_match, score_1, score_2, base)
            self._statut(id_match, "...")
        else:
            self.saisies[id_match] = (score_1, score_2)
            cache.retirer(self.compte, id_match)
            self._statut(id_match, "à finir")
        self.envoi = Clock.schedule_once(file.envoyer, DELAI_ENREGISTREMENT)

    def retour_envoi(self, file, id_match: int | None, etat: str, message: str):
        """Réponse à un envoi (voir FilePronos)."""
        if not self.contenu_accueil:
            return
        sauvegarde = App.get_running_app().cache.lire("pronos", compte_courant())  # type: ignore
        if sauvegarde:
            self.pronos = {p["id_match"]: p for p in sauvegarde[0]}
        if etat == "attente":
            self.message(message)
            for ligne in App.get_running_app().cache.a_envoyer(compte_courant()):  # type: ignore
                self._statut(ligne["id_match"], "en attente")
        elif etat == "valide":
            self.message(self.alerte)
            self._statut(id_match, "validé")  # type: ignore
        else:  # refusé ou modifié ailleurs : on réaffiche ce que le serveur a gardé
            self.alerte = message
            self.message(message)
            self.affichage = None
            self.maj_donnee()
            if etat == "refuse":  # la copie des matchs est sans doute en retard : on la redemande
                App.get_running_app().cache.perimer(f"matchs?id_evenement={self.id_evenement}")  # type: ignore
                self.choisir_championnat(self.contenu_accueil.ids.championnat.text)

    def _statut(self, id_match: int, texte: str):
        if id_match in self.widgets_matchs:
            self.widgets_matchs[id_match].statut(texte)
