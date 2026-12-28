import json

from kivy.app import App
from kivy.factory import Factory
from kivy.metrics import dp
from kivy.properties import ColorProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivymd.uix.anchorlayout import MDAnchorLayout
from kivymd.uix.boxlayout import MDBoxLayout


# Codes pays de l'API externe -> clés de images/drapeaux.json
CODES_PAYS = {
    "alg": "algerie", "dza": "algerie", "ger": "allemagne", "deu": "allemagne", "eng": "angleterre",
    "arg": "argentine", "aus": "australie", "aut": "autriche", "bel": "belgique", "bra": "bresil",
    "can": "canada", "chn": "chine", "kor": "coree_du_sud", "cro": "croatie", "hrv": "croatie",
    "den": "danemark", "dnk": "danemark", "egy": "egypte", "esp": "espagne", "usa": "etats_unis",
    "fra": "france", "hkg": "hong_kong", "hun": "hongrie", "ind": "inde", "ita": "italie",
    "jpn": "japon", "kaz": "kazakhstan", "lux": "luxembourg", "mac": "macao", "mda": "moldavie",
    "mon": "monaco", "mco": "monaco", "ngr": "nigeria", "nga": "nigeria", "ned": "pays_bas",
    "nld": "pays_bas", "wal": "pays_de_galles", "pol": "pologne", "pur": "porto_rico",
    "pri": "porto_rico", "por": "portugal", "prt": "portugal", "cze": "republique_tcheque",
    "rou": "roumanie", "rus": "russie", "sgp": "singapour", "sin": "singapour", "svk": "slovaquie",
    "slo": "slovenie", "svn": "slovenie", "swe": "suede", "tpe": "taipei_chinois",
    "tha": "thailande", "ukr": "ukraine",
}


class PlayerButton(ButtonBehavior, MDBoxLayout):
    pass


class ScoreButton(ButtonBehavior, MDAnchorLayout):
    """Bouton +/- du score.
    Basé sur MDAnchorLayout (fond en RoundedRectangle, icône centrée) et non sur MDIconButton (SmoothRoundedRectangle) : avec une couleur de fond translucide, le liseré d'antialiasing de Smooth* échappe à la découpe du ScrollView.
    """
    icon = StringProperty("blank")
    icon_color = ColorProperty([1, 1, 1, 1])
    couleur = ColorProperty([0.3, 0.3, 0.3, 0.7])
    couleur_desactivee = ColorProperty([0.3, 0.3, 0.3, 0.7])

Factory.register("ScoreButton", cls=ScoreButton)
Factory.register("PlayerButton", cls=PlayerButton)

class Matchs(MDBoxLayout):
    def __init__(self, joueur_1, joueur_2, pays_1, pays_2, nombre_de_sets, resultat,
                 prono=None, modifiable=True, on_prono=None,
                 lecture_seule=False):
        super().__init__()
        self.joueur_1 = joueur_1
        self.joueur_2 = joueur_2
        self.pays_1 = pays_1
        self.pays_2 = pays_2
        self.parier_joueur = {1: False, 2: False}
        self.fonction_parier = False
        self.nombre_de_sets = nombre_de_sets
        self.resultat = resultat
        self.pari_possible = modifiable and not lecture_seule and self.resultat.get('etat') == 'prevu'
        self.on_prono = None  # branché après la restauration, pour ne pas renvoyer le prono
        self.charger_match()
        if prono: self.restaurer_prono(*prono)
        self.maj_bouton()
        if lecture_seule: self.retirer_boutons()
        self.on_prono = on_prono


    def retirer_boutons(self):
        """Enlève les boutons + et - : seul le score parié reste affiché."""
        for joueur in (1, 2):
            boite = self.ids[f'score_joueur_{joueur}'].parent.parent
            for nom in (f'moins_joueur_{joueur}', f'plus_joueur_{joueur}'):
                boite.remove_widget(self.ids[nom])
            boite.width = dp(40)


    def restaurer_prono(self, score_1: int, score_2: int):
        """Affiche un prono déjà saisi, avec le vainqueur choisi en vert."""
        self.ids.score_joueur_1.text = str(score_1)
        self.ids.score_joueur_2.text = str(score_2)
        app = App.get_running_app()
        if app is None:
            raise RuntimeError("Aucune application Kivy n'est en cours.")
        for joueur, score, autre in ((1, score_1, score_2), (2, score_2, score_1)):
            if score > autre:
                self.ids[f'joueur_{joueur}'].md_bg_color = app.vert
                self.parier_joueur[joueur] = True


    def statut(self, texte: str):
        self.ids.etat.text = texte


    def signaler_prono(self):
        if self.on_prono:
            self.on_prono(int(self.score(1)), int(self.score(2)))


    def charger_match(self):
        self.ids.nom_joueur_1.text = self.joueur_1
        self.ids.nom_joueur_2.text = self.joueur_2
        self.ids.resultat_joueur_1.text = str(self.resultat.get('1') if self.resultat.get('1') is not None else '')
        self.ids.resultat_joueur_2.text = str(self.resultat.get('2') if self.resultat.get('2') is not None else '')
        self.ids.drapeau_joueur_1.source = self.charger_drapeau(self.pays_1)
        self.ids.drapeau_joueur_2.source = self.charger_drapeau(self.pays_2)
        self.ids.photo_joueur_1.source = self.charger_photo(self.joueur_1)
        self.ids.photo_joueur_2.source = self.charger_photo(self.joueur_2)
        self.ids.etat.text = self.resultat.get('etat')
        self.ids.etat.color = self.couleur_etat(self.resultat.get('etat'))


    def maj_bouton(self):
        if self.pari_possible:
            score_joueur_1 = int(self.score(1))
            score_joueur_2 = int(self.score(2))
            self.ids.moins_joueur_1.disabled = score_joueur_1 <= 0
            self.ids.plus_joueur_1.disabled = score_joueur_1 >= self.nombre_de_sets
            self.ids.moins_joueur_2.disabled = score_joueur_2 <= 0
            self.ids.plus_joueur_2.disabled = score_joueur_2 >= self.nombre_de_sets

        else:
            self.ids.moins_joueur_1.disabled = True
            self.ids.plus_joueur_1.disabled = True
            self.ids.moins_joueur_2.disabled = True
            self.ids.plus_joueur_2.disabled = True


    def modifier_score_pari(self, joueur, operation):
        if not self.pari_possible: return
        match joueur:
            case 1:
                score = int(self.ids.score_joueur_1.text)
            case 2:
                score = int(self.ids.score_joueur_2.text)
            case _:
                return

        match operation:
            case '+':
                score += 1
                if score == self.nombre_de_sets: self.parier(joueur)
            case '-':
                if self.parier_joueur[joueur] and not self.fonction_parier:
                    self.parier_joueur[joueur] = False
                    match joueur:
                        case 1:
                            self.ids.joueur_1.md_bg_color = (0, 0, 0, 0)
                        case 2:
                            self.ids.joueur_2.md_bg_color = (0, 0, 0, 0)
                        case _: return
                score -= 1

        self.ids.score_joueur_1.text = str(score) if joueur == 1 else self.ids.score_joueur_1.text
        self.ids.score_joueur_2.text = str(score) if joueur == 2 else self.ids.score_joueur_2.text

        self.maj_bouton()
        if not self.fonction_parier: self.signaler_prono()


    def parier(self, joueur):
        if not self.pari_possible: return
        self.fonction_parier = True
        app = App.get_running_app()
        if app is None:
            raise RuntimeError("Aucune application Kivy n'est en cours.")
        match joueur:
            case 1:
                if self.parier_joueur[1]:
                    self.ids.joueur_1.md_bg_color = (0, 0, 0, 0)
                    self.modifier_score_pari(1, '-')
                else:
                    self.ids.joueur_1.md_bg_color = app.vert
                    self.ids.score_joueur_1.text = str(self.nombre_de_sets)
                    if self.parier_joueur[2]: self.parier(2)
                self.maj_bouton()
                self.parier_joueur[1] = not self.parier_joueur[1]
            case 2:
                if self.parier_joueur[2]:
                    self.ids.joueur_2.md_bg_color = (0, 0, 0, 0)
                    self.modifier_score_pari(2, '-')
                else:
                    self.ids.joueur_2.md_bg_color = app.vert
                    self.ids.score_joueur_2.text = str(self.nombre_de_sets)
                    if self.parier_joueur[1]: self.parier(1)

                self.maj_bouton()
                self.parier_joueur[2] = not self.parier_joueur[2]
            case _:
                print('Joueur inconnu')
        self.fonction_parier = False
        self.signaler_prono()


    def charger_drapeau(self, pays='inconnu'):
        try:
            with open(f'images/drapeaux.json', 'r') as f:
                dico_drapeaux = json.load(f)
            code = str(pays).lower()
            pays = CODES_PAYS.get(code, code)
            return f'images/drapeaux/{dico_drapeaux[pays]}'
        except:
            return 'images/drapeaux/inconnu.jpg'


    def charger_photo(self, joueur='inconnu'):
        try:
            with open(f'images/joueurs.json', 'r') as f:
                dico_joueurs = json.load(f)
            return f'images/joueurs/{dico_joueurs[joueur]}'
        except:
            return 'images/joueurs/inconnu.jpg'


    def score(self, joueur):
        match joueur:
            case 1:
                return self.ids.score_joueur_1.text
            case 2:
                return self.ids.score_joueur_2.text
            case _:
                return 'erreur'

    def couleur_etat(self, etat: str) -> ColorProperty:
        """Fonction pour renvoyer la couleur du texte de l'état du match"""
        app = App.get_running_app()
        if app is None: return ColorProperty('#CCCCCC')
        if etat == 'en cours': return app.texte_base
        elif etat == 'prévu': return app.bleu
        else: return app.vert