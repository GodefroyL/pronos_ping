"""« Base locale d'abord, API ensuite », et envoi des pronos en attente."""

import time

from kivy.app import App
from kivy.clock import Clock
from kivy.event import EventDispatcher

from sources import api

DELAI_NOUVEL_ESSAI = 30  # secondes, tant qu'il reste des pronos à envoyer


def compte_courant() -> int:
    """Id de l'utilisateur connecté, 0 sinon."""
    session = App.get_running_app().session  # type: ignore
    return session.utilisateur.get("id_utilisateur", 0) if session.connecte else 0


def charger(cle: str, duree, afficher, echec, prive: bool = False) -> None:
    """Affiche la copie locale, puis interroge l'API si elle date de plus de `duree` secondes.

    cle: aussi le chemin de l'API ('matchs?id_evenement=x', 'pronos' ...)
    duree: secondes, ou fonction(donnees) -> secondes
    afficher(donnees): appelée avec la copie locale, puis de nouveau si l'API répond autre chose
    """
    app = App.get_running_app()
    compte = compte_courant() if prive else 0
    local = app.cache.lire(cle, compte)  # type: ignore
    if local:
        donnees, maj = local
        afficher(donnees)
        if time.time() - maj < (duree(donnees) if callable(duree) else duree):
            return
    depart = time.time()

    def recu(donnees):
        if prive and compte != compte_courant():
            return  # déconnexion ou changement de compte entre-temps
        actuel = app.cache.lire(cle, compte)  # type: ignore
        if actuel and actuel[1] > depart:
            return  # une réponse plus récente a déjà été enregistrée
        app.cache.ecrire(cle, compte, donnees)  # type: ignore
        if not local or donnees != local[0]:
            afficher(donnees)

    if not prive:
        api.lire(cle, recu, echec)
        return

    session = app.session  # type: ignore

    def refus(message, statut):
        if statut == 401:
            session.fermer()
        echec(message, statut)

    api.avec_token(session, lambda token: api.lire(cle, recu, refus, token=token), echec)


class FilePronos(EventDispatcher):
    """Envoie un par un les pronos notés sur l'appareil. Le serveur seul décide.

    Évènement on_prono(id_match, etat, message), etat parmi :
    'valide', 'refuse', 'conflit', 'attente' (id_match None : pas de réseau ou session expirée).
    """

    __events__ = ("on_prono",)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.en_cours = False
        self.essai = None

    def on_prono(self, id_match, etat, message):
        pass

    def envoyer(self, *args) -> None:
        app = App.get_running_app()
        compte = compte_courant()
        if self.en_cours or not compte or not app.cache.a_envoyer(compte):  # type: ignore
            return
        self.en_cours = True
        self._appel("pronos", None, lambda pronos: self._suivant(compte, pronos), self._interrompre)

    def _appel(self, chemin, corps, succes, echec):
        session = App.get_running_app().session  # type: ignore

        def refus(message, statut):
            if statut == 401:
                session.fermer()
            echec(message, statut)

        def avec(token):
            if corps is None:
                api.lire(chemin, succes, refus, token=token)
            else:
                api.appeler(chemin, corps, succes, refus, token=token)

        api.avec_token(session, avec, echec)

    def _interrompre(self, message, statut):
        """Réseau, serveur ou session : les pronos restent dans la file."""
        self.en_cours = False
        if statut == 401:
            message = "Reconnecte-toi pour envoyer tes pronos."
        elif statut is None:
            message = "Hors connexion : ton prono est noté et sera envoyé au retour du réseau."
        else:
            message = f"Prono noté, envoi impossible pour l'instant : {message}"
        self.dispatch("on_prono", None, "attente", message)
        if self.essai:
            self.essai.cancel()
        self.essai = Clock.schedule_once(self.envoyer, DELAI_NOUVEL_ESSAI)

    def _suivant(self, compte: int, pronos: list):
        cache = App.get_running_app().cache  # type: ignore
        if compte != compte_courant():
            self.en_cours = False
            return
        cache.ecrire("pronos", compte, pronos)
        file = cache.a_envoyer(compte)
        if not file:
            self.en_cours = False
            return

        ligne = file[0]
        id_match, voulu = ligne["id_match"], (ligne["score_1"], ligne["score_2"])
        base = None if ligne["base_1"] is None else (ligne["base_1"], ligne["base_2"])
        serveur = next(((p["score_joueur_1"], p["score_joueur_2"])
                        for p in pronos if p["id_match"] == id_match), None)

        if serveur == voulu:  # déjà enregistré (réponse perdue lors d'un envoi précédent)
            cache.retirer(compte, id_match)
            self.dispatch("on_prono", id_match, "valide", "")
            self._suivant(compte, pronos)
            return
        if serveur != base:  # modifié depuis un autre appareil
            cache.retirer(compte, id_match)
            self.dispatch("on_prono", id_match, "conflit",
                          "Un prono a été modifié depuis un autre appareil : il est conservé.")
            self._suivant(compte, pronos)
            return

        def enregistre(reponse):
            if compte != compte_courant():
                self.en_cours = False
                return
            a_jour = {p["id_match"]: p for p in pronos}
            a_jour.update({p["id_match"]: p for p in reponse})
            cache.envoye(compte, id_match, *voulu)
            cache.ecrire("pronos", compte, list(a_jour.values()))
            self.dispatch("on_prono", id_match, "valide", "")
            self._suivant(compte, list(a_jour.values()))

        def refuse(message, statut):
            if statut != 400:
                self._interrompre(message, statut)
                return
            cache.refuser(compte, id_match, *voulu, message)
            self.dispatch("on_prono", id_match, "refuse", message)
            self._suivant(compte, pronos)

        corps = {"id_match": id_match, "score_joueur_1": voulu[0], "score_joueur_2": voulu[1]}
        self._appel("pronos", [corps], enregistre, refuse)
