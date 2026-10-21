"""Tests unitaires pour la validation du modèle d'assignation d'administrateur."""

import pytest
from bson import ObjectId

from fastApiProject.app.models.admin_assignment_model import (
    AdminAssignmentCreate,
    AdminAssignmentLink,
    AdminAssignmentNone,
)


class TestAdminAssignmentModels:
    """Teste la validation du modèle d'assignation d'administrateur."""

    def test_admin_assignment_link_model(self):
        """Test de validation du modèle AdminAssignmentLink."""
        admin_id = str(ObjectId())
        assignment = AdminAssignmentLink(mode="link_existing", admin_user_id=admin_id)

        assert assignment.mode == "link_existing"
        assert assignment.admin_user_id == admin_id

    def test_admin_assignment_create_model(self):
        """Test de validation du modèle AdminAssignmentCreate."""
        assignment = AdminAssignmentCreate(
            mode="create_new",
            email="newadmin@example.com",
            password="SecurePass123!",  # pragma: allowlist secret
            prenom="Jean",
            nom="Dupont",
        )

        assert assignment.mode == "create_new"
        assert assignment.email == "newadmin@example.com"
        assignment.validate_password_strength()

    def test_admin_assignment_create_weak_password(self):
        """Test qu'un mot de passe faible échoue à la validation."""
        assignment = AdminAssignmentCreate(
            mode="create_new",
            email="newadmin@example.com",
            password="weak",  # pragma: allowlist secret
            prenom="Jean",
            nom="Dupont",
        )

        with pytest.raises(ValueError):
            assignment.validate_password_strength()

    def test_admin_assignment_none_model(self):
        """Test du modèle AdminAssignmentNone."""
        assignment = AdminAssignmentNone(mode="none")
        assert assignment.mode == "none"
