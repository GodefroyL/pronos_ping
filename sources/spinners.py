"""Liste déroulante commune à toute l'application (apparence dans kv/composants/spinners.kv)."""

from kivy.uix.dropdown import DropDown
from kivy.uix.spinner import Spinner, SpinnerOption


class SpinnerApp(Spinner):
    """Champ arrondi qui grandit avec son texte."""


class OptionApp(SpinnerOption):
    """Un choix de la liste, sur plusieurs lignes si besoin."""


class ListeApp(DropDown):
    """Liste des choix, qui défile si elle est trop longue."""
