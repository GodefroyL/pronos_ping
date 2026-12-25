"""Champ de saisie commun (apparence dans kv/composants/champs.kv)."""

from kivy.core.text import Label as TexteMesure
from kivy.metrics import dp
from kivy.uix.textinput import TextInput


class ChampApp(TextInput):
    """Champ arrondi, peu haut, dont la largeur suit le texte."""

    def largeur(self, texte: str, indication: str, masque: bool, place: float) -> float:
        """Largeur du texte saisi (ou de l'indication), entre dp(160) et la place disponible."""
        affiche = (self.password_mask * len(texte) if masque else texte) or indication
        mesure = TexteMesure(font_size=self.font_size, font_name=self.font_name)
        # marges du champ + un peu d'air pour le curseur
        voulue = mesure.get_extents(affiche)[0] + dp(32)
        return min(max(voulue, dp(160)), place)
