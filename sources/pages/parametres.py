"""Classe pou la page des paramètres de l'application"""

from kivy.app import App

from sources.base import Base

class Parametres(Base):
    def changer_de_compte(self):
        """Déconnecte l'utilisateur connecté, puis ouvre la page de connexion (aussi s'il n'y a personne de connecté)."""
        app = App.get_running_app()
        if app.session.connecte:
            app.session.fermer()
        app.aller(page='connexion', direction='left')
