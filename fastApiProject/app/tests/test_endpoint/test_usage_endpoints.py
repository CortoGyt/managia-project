"""Tests des endpoints de consommation : hiérarchie, options de hiérarchie et consommation du mois
courant."""

import uuid
from datetime import datetime, timezone

import pytest
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)
from app.tests.conftest import ID_ORG_TEST

ORG = str(ID_ORG_TEST)
EMAIL_FORMATEUR = "test.formateur@test.com"
EMAIL_FORME = "test.forme@test.com"
USD = 1_000_000
ID_DOC_ORGANISME = f"organisme:{ID_ORG_TEST}"


@pytest.fixture
def reglages_neutres(mongo_access):
    """Taux 1 pour 1 et marge nulle, sans surcharge de l'organisme de test ; les réglages sont restaurés ensuite."""
    reglages = mongo_access.reglages_collection
    sauvegarde = list(reglages.find({"_id": {"$in": ["global", ID_DOC_ORGANISME]}}))
    reglages.delete_many({"_id": {"$in": ["global", ID_DOC_ORGANISME]}})
    reglages.insert_one({"_id": "global", "taux_usd_eur_micros": USD, "marge_bp": 0})
    yield
    reglages.delete_many({"_id": {"$in": ["global", ID_DOC_ORGANISME]}})
    if sauvegarde:
        reglages.insert_many(sauvegarde)


def semer(
    mongo_access,
    user_email,
    modele,
    micros_usd,
    created_at,
    type_ligne=TypeConsommation.TEXT,
):
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(
            organism_id=ORG,
            user_email=user_email,
            type=type_ligne,
            modelused=modele,
            tokens_in=100,
            tokens_out=50,
            statut=StatutConsommation.FINALISEE,
            cout_statut=StatutCout.FOURNI,
            cost_usd_micros=micros_usd,
            request_id=uuid.uuid4().hex,
            created_at=created_at,
            finalisee_at=created_at,
        ).model_dump()
    )


@pytest.mark.usage
class TestEndpointsDeConsommation:
    """Tests des endpoints /usage (rapports d'usage par utilisateur et hiérarchiques)."""

    def test_hierarchie_refusee_sans_connexion(self, client):
        """Une requête non authentifiée vers /usage/hierarchy doit être rejetée."""
        response = client.get("/usage/hierarchy")
        assert response.status_code in [401, 403]

    def test_hierarchie_renvoie_les_cles_attendues(self, client, tokens_de_connexion):
        """L'endpoint d'usage hiérarchique renvoie les clés de dictionnaire attendues."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/usage/hierarchy", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "access_level" in data

    def test_options_de_hierarchie_refusees_sans_connexion(self, client):
        """Une requête non authentifiée vers /usage/hierarchy-options doit être rejetée."""
        response = client.get("/usage/hierarchy-options")
        assert response.status_code in [401, 403]

    def test_options_de_hierarchie_renvoient_un_dictionnaire_filtrable(self, client, tokens_de_connexion):
        """L'endpoint des options hiérarchiques renvoie un dictionnaire filtrable."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/usage/hierarchy-options", headers=headers)
        assert response.status_code == 200
        assert isinstance(response.json(), dict)

    def test_hierarchie_avec_filtre_renvoie_la_consommation_de_l_entite_demandee(self, client, tokens_de_connexion):
        """Avec filter_type et filter_id, /usage/hierarchy renvoie la consommation de l'entité demandée."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get(
            "/usage/hierarchy",
            params={"filter_type": "user", "filter_id": "inconnu@example.com"},
            headers=headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filtered_by"] == {"type": "user", "id": "inconnu@example.com"}
        assert data["total_requests"] == 0

    def test_hierarchie_accessible_a_chaque_role_avec_son_niveau_d_acces(self, client, tokens_de_connexion):
        """Chaque rôle voit des données : formateur et élève ne doivent pas échouer, juste voir moins."""
        for role in ["formateur", "student"]:
            headers = {"Authorization": f"Bearer {tokens_de_connexion[role]}"}
            response = client.get("/usage/hierarchy", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert "access_level" in data

    def test_consommation_du_mois_refusee_sans_connexion(self, client):
        """Une requête non authentifiée vers /usage/my-current-month doit être rejetée."""
        response = client.get("/usage/my-current-month")
        assert response.status_code in [401, 403]

    def test_consommation_du_mois_renvoie_une_structure_valide(self, client, tokens_de_connexion):
        """Un utilisateur authentifié obtient une réponse UserGlobalUsage valide pour le mois en cours."""
        headers = {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}
        response = client.get("/usage/my-current-month", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "total_cost" in data
        assert "total_requests" in data
        assert "details" in data
        assert isinstance(data["details"], list)

    def test_consommation_du_mois_ne_contient_que_les_lignes_de_l_utilisateur(
        self, client, tokens_de_connexion, mongo_access, reglages_neutres
    ):
        """L'endpoint d'usage du mois en cours renvoie UNIQUEMENT les lignes du registre de l'utilisateur authentifié, pas celles des autres."""
        token_a = tokens_de_connexion["formateur"]
        token_b = tokens_de_connexion["student"]
        assert token_a, "Jeton du formateur non disponible"
        assert token_b, "Jeton de l'élève non disponible"

        registre = mongo_access.consommation_collection
        registre.delete_many({"user_email": {"$in": [EMAIL_FORMATEUR, EMAIL_FORME]}})

        # Ancré au jour 1 du mois en cours pour que ce test ne dépende jamais du mois d'exécution réel
        debut_du_mois = datetime.now(timezone.utc).replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )
        semer(
            mongo_access,
            EMAIL_FORMATEUR,
            "gpt-4",
            1_500_000,
            debut_du_mois.replace(hour=10, minute=30),
        )
        semer(
            mongo_access,
            EMAIL_FORMATEUR,
            "dall-e-3",
            2 * USD,
            debut_du_mois.replace(hour=14, minute=45),
            type_ligne=TypeConsommation.IMAGE,
        )
        semer(
            mongo_access,
            EMAIL_FORME,
            "gpt-3.5",
            800_000,
            debut_du_mois.replace(hour=11),
        )
        semer(
            mongo_access,
            EMAIL_FORME,
            "mistral-small",
            1 * USD,
            debut_du_mois.replace(hour=16, minute=30),
        )

        try:
            reponse_a = client.get(
                "/usage/my-current-month",
                headers={"Authorization": f"Bearer {token_a}"},
            )
            reponse_b = client.get(
                "/usage/my-current-month",
                headers={"Authorization": f"Bearer {token_b}"},
            )
        finally:
            registre.delete_many(
                {"user_email": {"$in": [EMAIL_FORMATEUR, EMAIL_FORME]}}
            )

        assert reponse_a.status_code == 200
        details_a = reponse_a.json()["details"]
        assert sorted(item["modelused"] for item in details_a) == ["dall-e-3", "gpt-4"]
        assert sorted(item["cost"] for item in details_a) == [1.5, 2.0]
        assert reponse_a.json()["total_cost"] == 3.5
        assert reponse_a.json()["total_requests"] == 2

        assert reponse_b.status_code == 200
        details_b = reponse_b.json()["details"]
        assert sorted(item["modelused"] for item in details_b) == [
            "gpt-3.5",
            "mistral-small",
        ]
        assert reponse_b.json()["total_cost"] == 1.8
