"""
Tests d'intégration : SuperAdmin créé au démarrage à partir du .env (creer_superadmin).

Un compte créé sur une installation neuve doit permettre de se connecter, et un second appel
ne doit rien créer de plus.
"""

import app.connector.connectorBDD as module_connecteur
from app.core.config import settings

EMAIL = "superadmin.initial@example.com"
MOT_DE_PASSE = "MotDePasseInitial123!"  # pragma: allowlist secret


def test_le_superadmin_cree_au_demarrage_peut_se_connecter(client, mongo_access, monkeypatch, suivi_documents):
    mongo_access.utilisateurs_collection.delete_many({"email": EMAIL})
    monkeypatch.setattr(settings, "SUPERADMIN_EMAIL", EMAIL)
    monkeypatch.setattr(settings, "SUPERADMIN_PASSWORD", MOT_DE_PASSE)

    mongo_access.creer_superadmin()
    compte = mongo_access.utilisateurs_collection.find_one({"email": EMAIL})
    assert compte is not None
    suivi_documents.suivre_document("utilisateurs", compte["_id"])

    assert compte["roles"] == ["SuperAdmin"]
    assert compte["prenom"] == settings.SUPERADMIN_PRENOM
    assert compte["nom"] == settings.SUPERADMIN_NOM

    # Avant le correctif, la connexion plantait en 500 (prenom, nom et matricule manquants)
    reponse = client.post("/auth/token", data={"username": EMAIL, "password": MOT_DE_PASSE})
    assert reponse.status_code == 200, reponse.text

    # Second démarrage : rien de plus
    mongo_access.creer_superadmin()
    assert mongo_access.utilisateurs_collection.count_documents({"email": EMAIL}) == 1


def test_un_mot_de_passe_hors_regle_ne_cree_aucun_compte(mongo_access, monkeypatch):
    mongo_access.utilisateurs_collection.delete_many({"email": EMAIL})
    monkeypatch.setattr(settings, "SUPERADMIN_EMAIL", EMAIL)
    monkeypatch.setattr(settings, "SUPERADMIN_PASSWORD", "admin")  # pragma: allowlist secret
    erreurs = []
    monkeypatch.setattr(module_connecteur.logger, "error", lambda message, *a, **k: erreurs.append(message))

    mongo_access.creer_superadmin()

    # Avant le correctif, le compte était créé avec un mot de passe que la connexion refusait
    assert mongo_access.utilisateurs_collection.find_one({"email": EMAIL}) is None
    assert len(erreurs) == 1
    assert "SUPERADMIN_PASSWORD refusé" in erreurs[0]
