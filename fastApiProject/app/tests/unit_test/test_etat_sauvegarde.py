"""État de la sauvegarde MongoDB : calcul de l'alerte (service) et accès à GET /admin/sauvegarde."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from app.api.dependencies import obtenir_utilisateur_courant
from app.api.endpoints.admin import obtenir_service_admin, router
from app.models.users_model import UserDisplay
from app.services import admin_service as module_admin
from app.services.admin_service import AdminService
from fastapi import FastAPI
from fastapi.testclient import TestClient

MAINTENANT = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)


class _Curseur:
    """Imite find().sort().limit() de pymongo sur une liste de lignes."""

    def __init__(self, lignes):
        self.lignes = list(lignes)

    def sort(self, champ, sens):
        self.lignes.sort(key=lambda ligne: ligne[champ], reverse=sens < 0)
        return self

    def limit(self, nombre):
        self.lignes = self.lignes[:nombre]
        return self

    def __iter__(self):
        return iter(self.lignes)


def _service(document, monkeypatch, app_env="prod", historique=()):
    """AdminService sans base réelle : etat_systeme_db renvoie le document, l'historique les lignes données."""
    monkeypatch.setattr(module_admin.settings, "APP_ENV", app_env)
    etat = SimpleNamespace(find_one=lambda filtre: document)
    lignes = SimpleNamespace(find=lambda filtre, projection: _Curseur(historique))
    service = object.__new__(AdminService)
    service.db = {"etat_systeme_db": etat, "historique_sauvegardes_db": lignes}
    return service


def test_sauvegarde_recente_pas_d_alerte(monkeypatch):
    document = {"_id": "sauvegarde", "derniere_reussite": MAINTENANT - timedelta(hours=12), "taille_octets": 71270}

    etat = _service(document, monkeypatch).obtenir_etat_sauvegarde(MAINTENANT)

    assert etat["surveillee"] is True
    assert etat["en_alerte"] is False
    assert etat["age_heures"] == 12.0
    assert etat["taille_octets"] == 71270


def test_sauvegarde_de_plus_de_26_h_en_alerte(monkeypatch):
    document = {"_id": "sauvegarde", "derniere_reussite": MAINTENANT - timedelta(hours=27)}

    etat = _service(document, monkeypatch).obtenir_etat_sauvegarde(MAINTENANT)

    assert etat["en_alerte"] is True
    assert etat["age_heures"] == 27.0


def test_aucune_sauvegarde_enregistree_en_alerte(monkeypatch):
    etat = _service(None, monkeypatch).obtenir_etat_sauvegarde(MAINTENANT)

    assert etat["en_alerte"] is True
    assert etat["derniere_reussite"] is None
    assert etat["age_heures"] is None


def test_date_sans_fuseau_lue_comme_utc(monkeypatch):
    document = {"_id": "sauvegarde", "derniere_reussite": datetime(2026, 12, 3, 2, 0)}

    etat = _service(document, monkeypatch).obtenir_etat_sauvegarde(MAINTENANT)

    assert etat["age_heures"] == 12.0
    assert etat["derniere_reussite"] == "2026-12-03T02:00:00+00:00"


def test_hors_production_jamais_d_alerte(monkeypatch):
    etat = _service(None, monkeypatch, app_env="dev").obtenir_etat_sauvegarde(MAINTENANT)

    assert etat["surveillee"] is False
    assert etat["en_alerte"] is False


def test_historique_du_plus_recent_au_plus_ancien(monkeypatch):
    historique = [
        {"date": MAINTENANT - timedelta(days=2), "resultat": "reussite", "taille_octets": 70000},
        {"date": MAINTENANT - timedelta(hours=12), "resultat": "echec", "taille_octets": None},
        {"date": MAINTENANT - timedelta(days=1), "resultat": "reussite", "taille_octets": 71000},
    ]

    etat = _service(None, monkeypatch, historique=historique).obtenir_etat_sauvegarde(MAINTENANT)

    resultats = []
    for ligne in etat["historique"]:
        resultats.append(ligne["resultat"])
    assert resultats == ["echec", "reussite", "reussite"]
    assert etat["historique"][0]["date"] == "2026-12-03T02:00:00+00:00"
    assert etat["historique"][1]["taille_octets"] == 71000


def test_historique_limite(monkeypatch):
    historique = []
    for jour in range(120):
        historique.append({"date": MAINTENANT - timedelta(days=jour), "resultat": "reussite", "taille_octets": 1})

    etat = _service(None, monkeypatch, historique=historique).obtenir_etat_sauvegarde(MAINTENANT)

    assert len(etat["historique"]) == module_admin.LIGNES_HISTORIQUE_SAUVEGARDE


def _utilisateur(role):
    return UserDisplay(
        _id="id_test",
        email=f"{role.lower()}@test.com",
        prenom="Test",
        nom=role,
        matricule=f"TEST-{role.upper()}",
        roles=[role],
        is_active=True,
        is_configured=True,
    )


@pytest.fixture
def client_admin():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_route_renvoie_l_etat_au_superadmin(client_admin):
    service = MagicMock()
    service.obtenir_etat_sauvegarde.return_value = {"surveillee": True, "en_alerte": False}
    client_admin.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: _utilisateur("SuperAdmin")
    client_admin.app.dependency_overrides[obtenir_service_admin] = lambda: service

    reponse = client_admin.get("/admin/sauvegarde")

    assert reponse.status_code == 200
    assert reponse.json() == {"surveillee": True, "en_alerte": False}


@pytest.mark.parametrize("role", ["Admin", "Formateur", "Formé"])
def test_route_refusee_aux_autres_roles(client_admin, role):
    service = MagicMock()
    client_admin.app.dependency_overrides[obtenir_utilisateur_courant] = lambda: _utilisateur(role)
    client_admin.app.dependency_overrides[obtenir_service_admin] = lambda: service

    reponse = client_admin.get("/admin/sauvegarde")

    assert reponse.status_code == 403
    service.obtenir_etat_sauvegarde.assert_not_called()
