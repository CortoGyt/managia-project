"""
Test : les dépendances et les routes les plus appelées, qui n'attendent rien, sont synchrones.

PyMongo est synchrone : appelé depuis une fonction async, chaque requête MongoDB fige toute l'API. Déclarée en
simple def, une dépendance ou une route est exécutée par FastAPI dans son pool de threads, et les attentes se
recouvrent (à 300 utilisateurs, toutes les routes attendaient derrière la boucle).
Repasser l'une d'elles en async def sans await réintroduirait le blocage : ce test le signale.
"""

import inspect

import pytest
from app.api import dependencies
from app.api.endpoints import groups, sessions, usage, users, users_management

FONCTIONS_SYNCHRONES = (
    (dependencies, "obtenir_utilisateur_courant"),
    (dependencies, "verifier_budget"),
    (users, "lire_mon_profil"),
    (sessions, "obtenir_modeles_disponibles"),
    (sessions, "lire_toutes_les_sessions"),
    (groups, "lister_groupes"),
    (groups, "lister_membres_avec_details"),
    (usage, "obtenir_usage_par_hierarchie"),
    (users_management, "obtenir_utilisateurs_accessibles"),
)

IDENTIFIANTS = []
for _, nom_de_fonction in FONCTIONS_SYNCHRONES:
    IDENTIFIANTS.append(nom_de_fonction)


@pytest.mark.parametrize("module, nom", FONCTIONS_SYNCHRONES, ids=IDENTIFIANTS)
def test_fonction_executee_dans_le_pool_de_threads(module, nom):
    assert not inspect.iscoroutinefunction(inspect.unwrap(getattr(module, nom)))
