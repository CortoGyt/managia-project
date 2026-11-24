"""
Tests pour ModelsConfigService.

Couverture :
- obtenir_tous_les_modeles()
- basculer_modele()
"""

from unittest.mock import MagicMock, patch

import pytest
from app.core.exceptions import AppException, ValidationException
from app.services.models_config_service import ModelsConfigService


@pytest.fixture
def service():
    """Crée une instance du service."""
    return ModelsConfigService()


@pytest.fixture
def faux_modeles():
    """Modèles simulés issus de la base de données."""
    return [
        {
            "_id": "id1",
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Fast text model",
            "type": "text",
            "provider": "openai",
            "is_active": True,
            "endpoint": "https://api.openai.com",
        },
        {
            "_id": "id2",
            "model_id": "dall-e-3",
            "display_name": "DALL-E 3",
            "description": "Image generation",
            "type": "image",
            "provider": "openai",
            "is_active": False,
            "endpoint": "https://api.openai.com",
        },
    ]


class TestLectureDeTousLesModeles:
    """Tests de obtenir_tous_les_modeles()."""

    @patch("app.services.models_config_service.ModelCRUD")
    def test_lecture_reussie_de_tous_les_modeles(self, mock_crud_class, service, faux_modeles):
        """Test de récupération réussie de tous les modèles."""
        mock_crud = MagicMock()
        mock_crud.lister_tous_les_modeles.return_value = faux_modeles
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.obtenir_tous_les_modeles()

        assert len(result) == 2
        assert result[0]["model_id"] == "gpt-4o-mini"
        assert result[1]["model_id"] == "dall-e-3"
        assert result[0]["is_active"] is True
        assert result[1]["is_active"] is False

    @patch("app.services.models_config_service.ModelCRUD")
    def test_lecture_quand_aucun_modele_n_existe(self, mock_crud_class, service):
        """Test de récupération quand aucun modèle n'existe."""
        mock_crud = MagicMock()
        mock_crud.lister_tous_les_modeles.return_value = []
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.obtenir_tous_les_modeles()

        assert result == []

    @patch("app.services.models_config_service.ModelCRUD")
    def test_erreur_du_crud_a_la_lecture_geree(self, mock_crud_class, service):
        """Test de la gestion d'erreur quand le CRUD échoue."""
        mock_crud = MagicMock()
        mock_crud.lister_tous_les_modeles.side_effect = Exception("DB connection error")
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.obtenir_tous_les_modeles()

        assert "Échec de la récupération des modèles" in exc_info.value.message


class TestActivationDUnModele:
    """Tests de basculer_modele()."""

    @patch("app.services.models_config_service.ModelCRUD")
    def test_activation_ou_desactivation_reussie(self, mock_crud_class, service):
        """Test d'activation/désactivation réussie d'un modèle."""
        mock_model = {"_id": "id1", "model_id": "gpt-4o-mini", "is_active": True}
        updated_model = {**mock_model, "is_active": False}

        mock_crud = MagicMock()
        mock_crud.obtenir_modele_par_id.return_value = mock_model
        mock_crud.mettre_a_jour_etat_actif_modele.return_value = True
        mock_crud.obtenir_modele_par_id.side_effect = [mock_model, updated_model]
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        result = service.basculer_modele("gpt-4o-mini", False)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["is_active"] is False
        mock_crud.mettre_a_jour_etat_actif_modele.assert_called_once()

    @patch("app.services.models_config_service.ModelCRUD")
    def test_activation_d_un_modele_inexistant(self, mock_crud_class, service):
        """Test d'activation/désactivation d'un modèle inexistant."""
        mock_crud = MagicMock()
        mock_crud.obtenir_modele_par_id.return_value = None
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(ValidationException) as exc_info:
            service.basculer_modele("invalid-id", True)

        assert "introuvable" in exc_info.value.message

    @patch("app.services.models_config_service.ModelCRUD")
    def test_echec_de_la_mise_a_jour_en_base(self, mock_crud_class, service):
        """Test lorsque la mise à jour en base échoue."""
        mock_model = {"model_id": "gpt-4o-mini", "_id": "id1"}

        mock_crud = MagicMock()
        mock_crud.obtenir_modele_par_id.return_value = mock_model
        mock_crud.mettre_a_jour_etat_actif_modele.return_value = False
        mock_crud_class.return_value = mock_crud
        service.crud = mock_crud

        with pytest.raises(AppException) as exc_info:
            service.basculer_modele("gpt-4o-mini", False)

        assert "échec" in exc_info.value.message.lower()


class TestMiseEnFormeDUnModele:
    """Tests de _formater_modele()."""

    def test_mise_en_forme_avec_tous_les_champs(self, service):
        """Test de mise en forme avec tous les champs."""
        raw_model = {
            "model_id": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "description": "Fast model",
            "type": "text",
            "provider": "openai",
            "is_active": True,
            "endpoint": "https://api.openai.com",
        }

        result = service._formater_modele(raw_model)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["display_name"] == "GPT-4o Mini"
        assert result["is_active"] is True

    def test_mise_en_forme_sans_les_champs_optionnels(self, service):
        """Test de mise en forme avec des champs optionnels manquants."""
        raw_model = {
            "model_id": "gpt-4o-mini",
            "type": "text",
            "is_active": True,
        }

        result = service._formater_modele(raw_model)

        assert result["model_id"] == "gpt-4o-mini"
        assert result["display_name"] == "gpt-4o-mini"
        assert result["description"] == ""
        assert result["provider"] == ""
