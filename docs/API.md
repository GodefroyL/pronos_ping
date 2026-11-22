# Contrat de l'API Django

Ce que l'app Kivy (`src/pronos_ping/api.py`) attend de l'API. URL de base : `PRONOS_PING_API_URL`
(défaut `http://127.0.0.1:8000/api`). Tout est en JSON. Authentification : en-tête
`Authorization: Token <token>` (compatible `rest_framework.authtoken`).

La pagination DRF (`{"results": [...], "next": ...}`) est acceptée, mais pas nécessaire.

## Authentification

| Méthode | URL | Corps | Réponse |
|---|---|---|---|
| POST | `auth/inscription/` | `{pseudo, mail, mdp, pays}` | `{token, utilisateur}` |
| POST | `auth/connexion/` | `{identifiant, mdp}` (identifiant = pseudo ou mail) | `{token, utilisateur}` |

`utilisateur` = `{id_utilisateur, pseudo, pays, mail, points_victoire, points_score}`.
Le mot de passe est chiffré côté serveur (hash Django) et n'est jamais renvoyé. Erreurs : 400/401 avec `{"detail": "..."}`.

## Lecture

| Méthode | URL | Accès | Réponse |
|---|---|---|---|
| GET | `joueurs/` | public | `[{id_joueur, nom, pays}]` |
| GET | `matchs/` | public | `[{id_match, championnat, tour, sexe, id_joueur_1, id_joueur_2, resultat}]` |
| GET | `utilisateurs/` | public | `[{id_utilisateur, pseudo, pays, points_victoire, points_score}]` (jamais mail ni mdp) |
| GET | `ligues/` | token | ligues de l'utilisateur : `[{id_ligue, nom, utilisateurs: [id_utilisateur, ...]}]` |
| GET | `pronos/` | token | pronos de l'utilisateur connecté (voir ci-dessous) |

- `resultat` est un objet : `{"1": 3, "2": 1, "etat": "fini"}` (`etat` : `prevu`, `en cours` ou `fini`).
- `sexe` : `"f"` ou `"h"` (champ ajouté au schéma pour le filtre de l'écran d'accueil).
- La ligue « générale » (id 0) n'est pas dans `ligues/` : c'est l'ensemble des utilisateurs.

## Écriture

`POST pronos/` (token) — corps : liste de `{id_match, score_joueur_1, score_joueur_2}`.
Crée ou met à jour le prono de l'utilisateur connecté pour chaque match (unicité `id_match` + utilisateur ;
l'utilisateur est celui du token, jamais lu dans le corps). Refuser (400) si le match n'est plus `prevu`.
Réponse : la liste des pronos complets :

```json
[{"id_prono": 12, "id_match": 3, "id_utilisateur": 7,
  "score_joueur_1": 3, "score_joueur_2": 1,
  "reussi_victoire": null, "reussi_score": null}]
```

`reussi_victoire` / `reussi_score` sont calculés par le serveur quand le match passe à `fini`
(`null` avant), ainsi que `points_victoire` / `points_score` des utilisateurs.

## Synchronisation côté app

1. Si connecté : envoi des pronos modifiés localement (`POST pronos/`).
2. Récupération de `joueurs/`, `matchs/`, `utilisateurs/`.
3. Si connecté : récupération de `ligues/` et `pronos/`.
4. Un 401 sur les appels avec token déconnecte localement l'utilisateur.

Les lectures sont complètes (pas de synchronisation incrémentale) : à revoir si le volume de matchs grandit.
