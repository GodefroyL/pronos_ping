"""Bouton commun à toute l'application (apparence dans kv/composants/boutons.kv)."""

from kivy.properties import ColorProperty
from kivy.uix.button import Button


class BoutonApp(Button):
    """Bouton arrondi, peu haut, dont la largeur suit le texte."""

    couleur = ColorProperty('#B02025')
