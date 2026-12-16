"""Tests unitaires pour la validation du modèle d'assignation d'administrateur."""

import pytest
from app.models.admin_assignment_model import (
    AdminAssignmentCreate,
    AdminAssignmentLink,
    AdminAssignmentNone,
)
from bson import ObjectId


class TestModelesDAssignationDAdmin:
    """Teste la validation du modèle d'assignation d'administrateur."""

    def test_le_modele_de_liaison_d_un_admin_est_valide(self):
        admin_id = str(ObjectId())
        assignation = AdminAssignmentLink(mode="link_existing", admin_user_id=admin_id)

        assert assignation.mode == "link_existing"
        assert assignation.admin_user_id == admin_id

    def test_le_modele_de_creation_d_un_admin_est_valide(self):
        assignation = AdminAssignmentCreate(
            mode="create_new",
            email="newadmin@example.com",
            password="SecurePass123!",  # pragma: allowlist secret
            prenom="Jean",
            nom="Dupont",
        )

        assert assignation.mode == "create_new"
        assert assignation.email == "newadmin@example.com"
        assignation.valider_force_mot_de_passe()

    def test_un_mot_de_passe_faible_echoue_a_la_creation_d_un_admin(self):
        assignation = AdminAssignmentCreate(
            mode="create_new",
            email="newadmin@example.com",
            password="weak",  # pragma: allowlist secret
            prenom="Jean",
            nom="Dupont",
        )

        with pytest.raises(ValueError) as erreur:
            assignation.valider_force_mot_de_passe()
        assert str(erreur.value) == "Le mot de passe doit contenir au moins 6 caractères"

    def test_le_modele_sans_admin_est_valide(self):
        assignation = AdminAssignmentNone(mode="none")
        assert assignation.mode == "none"
