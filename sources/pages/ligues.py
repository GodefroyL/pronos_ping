"""Page des ligues : mes ligues, création, recherche et adhésion."""

from kivy.app import App
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ObjectProperty
from kivy.uix.button import Button
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel

from sources import api
from sources.base import Base


class LiguesContenu(MDBoxLayout):
    """Contenu de la page ligues (règle KV <LiguesContenu>)."""

    creation_visible = BooleanProperty(False)


class Ligues(Base):
    contenu_ligues = ObjectProperty(None)

    def on_enter(self, *args):
        self.liste_ligues = []
        self.message("")
        if not App.get_running_app().session.connecte:  # type: ignore
            self.contenu_ligues.ids.liste_ligues_utilisateur.clear_widgets()
            self.contenu_ligues.ids.zone_liste_ligues.clear_widgets()
            self.message("Connecte-toi pour voir les ligues.")
            return
        self.recharger()

    # --- Appels à l'API ---

    def _appel(self, chemin: str, on_succes, corps: dict | None = None):
        """GET si corps est None, POST sinon, avec un token à jour."""
        def envoyer(token):
            if corps is None:
                api.lire(chemin, on_succes, self.echec, token=token)
            else:
                api.appeler(chemin, corps, on_succes, self.echec, token=token)

        api.avec_token(App.get_running_app().session, envoyer, self.echec)  # type: ignore

    def recharger(self):
        self._appel("ligues", self.afficher_ligues_utilisateur)
        self._appel("ligues/toutes", self.reception_ligues)

    def echec(self, message: str, statut: int | None):
        self.contenu_ligues.ids.bouton_valider.disabled = False
        self.message(message)

    def message(self, texte: str):
        self.contenu_ligues.ids.message.text = texte

    # --- Affichage ---

    def _bouton(self, texte: str, action, **kwargs) -> Button:
        bouton = Button(text=texte, background_normal="",
                        background_color=App.get_running_app().boutons_rouge, **kwargs)  # type: ignore
        bouton.bind(on_release=lambda *_: action())
        return bouton

    def _texte(self, texte: str, **kwargs) -> MDLabel:
        return MDLabel(text=texte, theme_text_color="Custom",
                       text_color=App.get_running_app().texte_base, **kwargs)  # type: ignore

    def afficher_ligues_utilisateur(self, ligues: list):
        """Un bouton par ligue, qui ouvre son classement."""
        zone = self.contenu_ligues.ids.liste_ligues_utilisateur
        zone.clear_widgets()
        for ligue in ligues:
            bouton = self._bouton(ligue["nom"], lambda l=ligue: self.voir_classement(l["nom"]),
                                  size_hint_x=None)
            bouton.bind(texture_size=lambda b, taille: setattr(b, "width", taille[0] + dp(24)))
            zone.add_widget(bouton)

    def reception_ligues(self, ligues: list):
        self.liste_ligues = ligues
        self.rechercher_ligue(self.contenu_ligues.ids.recherche.text)

    def afficher_liste_ligues(self, liste: list):
        zone = self.contenu_ligues.ids.zone_liste_ligues
        zone.clear_widgets()
        if not liste:
            zone.add_widget(self._texte("Aucune ligue trouvée", halign="center",
                                        adaptive_height=True))
        for ligue in liste:
            ligne = MDBoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            ligne.add_widget(self._texte(f"{ligue['nom']} ({ligue['nb_membres']})"))
            if not ligue["membre"]:
                ligne.add_widget(self._bouton("Rejoindre", lambda l=ligue: self.rejoindre_ligue(l),
                                              size_hint_x=None, width=dp(100)))
            elif ligue["nom"] != "Générale":
                ligne.add_widget(self._bouton("Quitter", lambda l=ligue: self.quitter_ligue(l),
                                              size_hint_x=None, width=dp(100)))
            zone.add_widget(ligne)

    # --- Actions ---

    def rechercher_ligue(self, texte: str):
        """Filtre la liste des ligues sur le nom, sans tenir compte de la casse."""
        texte = texte.strip().lower()
        self.afficher_liste_ligues([l for l in self.liste_ligues if texte in l["nom"].lower()])

    def creer_ligue(self):
        """Affiche ou masque le formulaire de création."""
        self.contenu_ligues.creation_visible = not self.contenu_ligues.creation_visible

    def valider_creation(self):
        nom = self.contenu_ligues.ids.nom_ligue.text.strip()
        if len(nom) < 3:
            self.message("Le nom doit faire au moins 3 caractères.")
            return
        self.contenu_ligues.ids.bouton_valider.disabled = True  # évite le double envoi

        def cree(ligue):
            self.contenu_ligues.ids.bouton_valider.disabled = False
            self.contenu_ligues.ids.nom_ligue.text = ""
            self.contenu_ligues.creation_visible = False
            self.message(f"Ligue « {ligue['nom']} » créée.")
            self.recharger()

        self._appel("ligues", cree, corps={"nom": nom})

    def rejoindre_ligue(self, ligue: dict):
        self._modifier_adhesion(ligue, "rejoindre", f"Tu as rejoint « {ligue['nom']} ».")

    def quitter_ligue(self, ligue: dict):
        self._modifier_adhesion(ligue, "quitter", f"Tu as quitté « {ligue['nom']} ».")

    def _modifier_adhesion(self, ligue: dict, action: str, confirmation: str):
        def fait(_resultat):
            self.message(confirmation)
            self.recharger()

        self._appel(f"ligues/{ligue['id_ligue']}/{action}", fait, corps={})

    def voir_classement(self, nom: str):
        app = App.get_running_app()
        app.root.get_screen("classements").ligue_choisie = nom  # type: ignore
        app.aller(page="classements")  # type: ignore
