"""Validation des champs de compte (côté app, pour guider l'utilisateur).

Ces contrôles ne remplacent pas ceux du serveur : l'API Django doit les refaire
(AUTH_PASSWORD_VALIDATORS) et surtout hacher le mot de passe (voir docs/API.md).
Le mot de passe n'est pas haché côté app : un hachage envoyé tel quel équivaudrait au mot de passe.
"""

import re

MDP_MIN = 10
MDP_MAX = 128
PSEUDO_MIN = 3
PSEUDO_MAX = 20

_RE_PSEUDO = re.compile(r"^[\w.-]+$")
_RE_MAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Mots de passe très courants (liste volontairement courte ; le serveur a la vraie liste de Django).
_COURANTS = {
    "password", "password1", "password123", "motdepasse", "motdepasse1", "motdepasse123",
    "azertyuiop", "azerty123", "azerty1234", "qwertyuiop", "qwerty123", "1234567890",
    "123456789", "12345678910", "0123456789", "0000000000", "1111111111", "iloveyou123",
    "pingpong", "pingpong123", "tennisdetable", "letmein123", "admin1234", "welcome123",
}


def verifier_pseudo(pseudo: str) -> list[str]:
    erreurs = []
    if not PSEUDO_MIN <= len(pseudo) <= PSEUDO_MAX:
        erreurs.append(f"Le pseudo doit faire entre {PSEUDO_MIN} et {PSEUDO_MAX} caractères.")
    elif not _RE_PSEUDO.match(pseudo):
        erreurs.append("Le pseudo ne peut contenir que des lettres, chiffres, « . », « - » et « _ ».")
    return erreurs


def verifier_mail(mail: str) -> list[str]:
    if len(mail) > 254 or not _RE_MAIL.match(mail):
        return ["Adresse mail invalide."]
    return []


def verifier_mdp(mdp: str, pseudo: str = "", mail: str = "") -> list[str]:
    """Retourne la liste des problèmes (vide si le mot de passe est acceptable)."""
    erreurs = []
    if len(mdp) < MDP_MIN:
        erreurs.append(f"Le mot de passe doit faire au moins {MDP_MIN} caractères.")
    if len(mdp) > MDP_MAX:
        erreurs.append(f"Le mot de passe ne doit pas dépasser {MDP_MAX} caractères.")
    if erreurs:
        return erreurs
    bas = mdp.lower()
    if bas in _COURANTS or len(set(bas)) < 5:
        erreurs.append("Ce mot de passe est trop courant ou trop répétitif.")
    for identite in (pseudo, mail.split("@")[0]):
        if len(identite) >= 3 and identite.lower() in bas:
            erreurs.append("Le mot de passe ne doit pas contenir ton pseudo ou ton adresse mail.")
            break
    return erreurs


def verifier_inscription(pseudo: str, mail: str, mdp: str, confirmation: str) -> list[str]:
    erreurs = verifier_pseudo(pseudo) + verifier_mail(mail) + verifier_mdp(mdp, pseudo, mail)
    if mdp != confirmation:
        erreurs.append("Les deux mots de passe ne correspondent pas.")
    return erreurs
