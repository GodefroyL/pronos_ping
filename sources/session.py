"""Session de l'utilisateur connecté : tokens JWT et profil, gardés sur l'appareil.

Le fichier est dans le dossier privé de l'application (user_data_dir), il permet de
rester connecté d'un lancement à l'autre jusqu'à la déconnexion (ou l'expiration du
refresh token, 30 jours côté API).
"""

from kivy.event import EventDispatcher
from kivy.properties import BooleanProperty, DictProperty, StringProperty
from kivy.storage.jsonstore import JsonStore

CLE = "session"


class Session(EventDispatcher):
    # Propriétés Kivy : les pages (.kv) se mettent à jour toutes seules à la connexion / déconnexion.
    connecte = BooleanProperty(False)
    pseudo = StringProperty("")
    token = StringProperty("")      # token d'accès, envoyé dans "Authorization: Bearer ..."
    refresh = StringProperty("")    # sert à obtenir un nouveau token d'accès
    utilisateur = DictProperty({})  # {id_utilisateur, pseudo, pays, mail, points_victoire, points_score}

    def __init__(self, chemin_fichier: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.stockage = JsonStore(chemin_fichier)
        self.charger()

    def charger(self) -> None:
        if not self.stockage.exists(CLE):
            return
        donnees = self.stockage.get(CLE)
        if not donnees.get("refresh"):
            return
        self.token = donnees.get("token", "")
        self.refresh = donnees["refresh"]
        self.utilisateur = donnees.get("utilisateur", {})
        self.pseudo = self.utilisateur.get("pseudo", "")
        self.connecte = True

    def sauvegarder(self) -> None:
        self.stockage.put(CLE, token=self.token, refresh=self.refresh, utilisateur=dict(self.utilisateur))

    def ouvrir(self, reponse: dict) -> None:
        """Enregistre la réponse de l'API à l'inscription ou à la connexion ({token, refresh, utilisateur})."""
        self.token = reponse["token"]
        self.refresh = reponse["refresh"]
        self.utilisateur = reponse["utilisateur"]
        self.pseudo = self.utilisateur.get("pseudo", "")
        self.connecte = True
        self.sauvegarder()

    def maj_token(self, token: str) -> None:
        """Nouveau token d'accès après un rafraîchissement."""
        self.token = token
        self.sauvegarder()

    def maj_utilisateur(self, utilisateur: dict) -> None:
        """Profil relu ou modifié depuis la page des paramètres."""
        self.utilisateur = utilisateur
        self.pseudo = utilisateur.get("pseudo", "")
        self.sauvegarder()

    def fermer(self) -> None:
        """Déconnexion : oublie les tokens et le profil."""
        self.connecte = False
        self.token = ""
        self.refresh = ""
        self.utilisateur = {}
        self.pseudo = ""
        if self.stockage.exists(CLE):
            self.stockage.delete(CLE)
