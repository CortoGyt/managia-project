"""Tests d'intégration de l'annulation d'une création d'organisme restée à moitié faite."""

from unittest.mock import AsyncMock

import pytest
from app.core.security import hacher_mot_de_passe
from app.crud.users_crud import UserCRUD
from app.models.organismes_model import OrganismeCreate
from app.models.users_model import UserCreate
from app.services.organisme_service import organisme_service
from app.services.preferences_service import preferences_service
from fastapi import HTTPException

CODE_ORG = "TESTORG_ANNULATION"


@pytest.mark.integration
class TestAnnulationCreationOrganisme:
    """Vérifie qu'un échec après la création de l'organisme ne laisse rien derrière lui."""

    @pytest.fixture
    def admin_existant(self, suivi_documents):
        """Crée un administrateur existant à lier au nouvel organisme."""
        cree = UserCRUD().creer_utilisateur(
            UserCreate(
                email="test.annulation.creation@test.com",
                password="TestTest123",  # pragma: allowlist secret
                roles=["Admin"],
                hashed_password=hacher_mot_de_passe("TestTest123"),  # pragma: allowlist secret
                is_active=True,
                nom="Test",
                prenom="Annulation",
            )
        )
        admin_id = str(cree["_id"])
        suivi_documents.suivre_document("utilisateurs", admin_id)
        return admin_id

    @pytest.mark.asyncio
    async def test_echec_de_l_affectation_annule_l_organisme_et_ses_preferences(
        self, admin_existant, mongo_access, monkeypatch
    ):
        creer_preferences = AsyncMock()
        supprimer_preferences = AsyncMock()
        monkeypatch.setattr(preferences_service, "creer_preferences_par_defaut", creer_preferences)
        monkeypatch.setattr(preferences_service, "supprimer_preferences_organisme", supprimer_preferences)

        def affectation_en_echec(org_id, admin_user_id):
            raise HTTPException(status_code=500, detail="Erreur de base de données")

        monkeypatch.setattr(organisme_service, "_lier_admin_existant", affectation_en_echec)

        org_create = OrganismeCreate(
            nom="Test Annulation",
            adresse="123 Test Street",
            ville="Paris",
            code_postal="75001",
            contact="test@testorg.com",
            org_code=CODE_ORG,
            admin_assignment={"mode": "link_existing", "admin_user_id": admin_existant},
        )

        try:
            with pytest.raises(HTTPException) as erreur:
                await organisme_service.creer_organisme_complet(org_create)

            # L'erreur d'origine remonte, l'organisme n'existe plus et ses préférences ont été supprimées
            assert erreur.value.status_code == 500
            assert mongo_access.organismes_collection.find_one({"org_code": CODE_ORG}) is None
            creer_preferences.assert_awaited_once()
            supprimer_preferences.assert_awaited_once_with(creer_preferences.await_args.args[0])
        finally:
            # Filet de sécurité : un organisme resté en base bloquerait les relances (index unique sur org_code)
            mongo_access.organismes_collection.delete_many({"org_code": CODE_ORG})
