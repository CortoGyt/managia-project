"""
Tests unitaires du filtrage par date dans usage_crud._get_combined_usage().

Teste la méthode étendue _get_combined_usage() avec les paramètres optionnels
period_start/period_end de type DATETIME pour vérifier le bon filtrage par le
champ created_at.
"""

from datetime import datetime

import pytest
from app.crud.usage_crud import UsageCRUD
from bson import ObjectId


@pytest.mark.usage
class TestUsageCRUDDateFiltering:
    """Tests du filtrage par plage de dates dans _get_combined_usage()."""

    def test_get_combined_usage_without_date_filter_returns_all(self, mongo_access, doc_tracker):
        """Sans paramètres de date, devrait renvoyer tous les enregistrements d'usage de l'utilisateur."""
        crud = UsageCRUD()

        user_email = "test_no_filter@example.com"

        # Création d'enregistrements d'usage sur plusieurs mois
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "tokens_out": 50, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "tokens_out": 25, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "dall-e", "cost": 2.0, "tokens_in": 100, "tokens_out": 0, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Requête sans filtre de date
        combined = crud._get_combined_usage([user_email])

        # Devrait renvoyer les 3 enregistrements
        assert len(combined) == 3
        costs = []
        for item in combined:
            costs.append(item["cost"])
        costs = sorted(costs)
        assert costs == [0.5, 1.0, 2.0]

    def test_get_combined_usage_with_period_start_filters_correctly(self, mongo_access, doc_tracker):
        """Avec period_start, ne devrait renvoyer que les enregistrements >= period_start."""
        crud = UsageCRUD()

        user_email = "test_period_start@example.com"

        # Création d'enregistrements d'usage sur plusieurs mois
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.5, "tokens_in": 80, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Requête avec period_start = 1er mars
        period_start = datetime(2026, 3, 1)
        combined = crud._get_combined_usage([user_email], period_start=period_start)

        # Devrait renvoyer 2 enregistrements (mars et août, pas janvier)
        assert len(combined) == 2
        costs = []
        for item in combined:
            costs.append(item["cost"])
        costs = sorted(costs)
        assert costs == [0.5, 1.5]

    def test_get_combined_usage_with_period_end_filters_correctly(self, mongo_access, doc_tracker):
        """Avec period_end, ne devrait renvoyer que les enregistrements < period_end (exclusif)."""
        crud = UsageCRUD()

        user_email = "test_period_end@example.com"

        # Création d'enregistrements d'usage
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.5, "tokens_in": 80, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Requête avec period_end = 1er août (exclusif, donc le 20 août ne devrait PAS être inclus)
        period_end = datetime(2026, 8, 1)
        combined = crud._get_combined_usage([user_email], period_end=period_end)

        # Devrait renvoyer 2 enregistrements (janvier et mars, pas août)
        assert len(combined) == 2
        costs = []
        for item in combined:
            costs.append(item["cost"])
        costs = sorted(costs)
        assert costs == [0.5, 1.0]

    def test_get_combined_usage_with_both_period_boundaries(self, mongo_access, doc_tracker):
        """Avec period_start et period_end, devrait renvoyer les enregistrements dans l'intervalle [start, end)."""
        crud = UsageCRUD()

        user_email = "test_both_boundaries@example.com"

        # Création d'enregistrements d'usage sur plusieurs mois
        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)},
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": datetime(2026, 3, 10)},
            {"user_email": user_email, "modelused": "dall-e", "cost": 2.0, "tokens_in": 100, "created_at": datetime(2026, 5, 20)},
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.5, "tokens_in": 80, "created_at": datetime(2026, 8, 20)},
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Requête du 1er mars au 1er août (exclusif)
        period_start = datetime(2026, 3, 1)
        period_end = datetime(2026, 8, 1)
        combined = crud._get_combined_usage([user_email], period_start, period_end)

        # Devrait renvoyer 2 enregistrements (mars et mai, pas janvier ni août)
        assert len(combined) == 2
        costs = []
        for item in combined:
            costs.append(item["cost"])
        costs = sorted(costs)
        assert costs == [0.5, 2.0]

    def test_get_combined_usage_filters_across_all_collections(self, mongo_access, doc_tracker):
        """Le filtrage par date devrait fonctionner sur prompt_db, image_db et video_db."""
        crud = UsageCRUD()

        user_email = "test_all_collections@example.com"

        # Insertion d'enregistrements dans les trois collections avec des dates variées
        prompt_rec = {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 3, 15)}
        prompt_rec["_id"] = ObjectId()
        mongo_access.prompt_db.insert_one(prompt_rec)
        doc_tracker.track("prompt", prompt_rec["_id"])

        image_rec = {"user_email": user_email, "modelused": "dall-e", "cost": 2.0, "tokens_in": 100, "created_at": datetime(2026, 3, 20)}
        image_rec["_id"] = ObjectId()
        mongo_access.image_db.insert_one(image_rec)
        doc_tracker.track("image", image_rec["_id"])

        video_rec = {"user_email": user_email, "modelused": "video-gen", "cost": 5.0, "tokens_in": 200, "created_at": datetime(2026, 2, 10)}
        video_rec["_id"] = ObjectId()
        mongo_access.video_db.insert_one(video_rec)
        doc_tracker.track("video", video_rec["_id"])

        # Requête pour mars uniquement (period_start=1er mars, period_end=1er avril)
        period_start = datetime(2026, 3, 1)
        period_end = datetime(2026, 4, 1)
        combined = crud._get_combined_usage([user_email], period_start, period_end)

        # Devrait renvoyer 2 enregistrements (requête et image de mars, pas la vidéo de février)
        assert len(combined) == 2
        types = []
        for item in combined:
            types.append(item["type"])
        types = sorted(types)
        assert types == ["image", "text"]

    def test_get_combined_usage_boundary_exact_match(self, mongo_access, doc_tracker):
        """Les enregistrements exactement à period_start devraient être inclus, ceux à period_end exclus."""
        crud = UsageCRUD()

        user_email = "test_boundaries@example.com"

        # Création d'enregistrements aux bornes exactes
        boundary_start = datetime(2026, 3, 1, 0, 0, 0)
        boundary_end = datetime(2026, 4, 1, 0, 0, 0)

        records = [
            {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": boundary_start},  # Devrait être inclus
            {"user_email": user_email, "modelused": "gpt-3.5", "cost": 0.5, "tokens_in": 50, "created_at": boundary_end},    # Devrait être exclu
        ]

        for rec in records:
            rec["_id"] = ObjectId()
            mongo_access.prompt_db.insert_one(rec)
            doc_tracker.track("prompt", rec["_id"])

        # Requête exactement sur mars
        combined = crud._get_combined_usage([user_email], boundary_start, boundary_end)

        # Devrait renvoyer un seul enregistrement (celui du début, pas celui de la fin)
        assert len(combined) == 1
        assert combined[0]["cost"] == 1.0

    def test_get_combined_usage_empty_result_when_no_matching_records(self, mongo_access, doc_tracker):
        """Un filtre de date sans enregistrement correspondant devrait renvoyer une liste vide."""
        crud = UsageCRUD()

        user_email = "test_empty@example.com"

        # Création d'un enregistrement
        rec = {"user_email": user_email, "modelused": "gpt-4", "cost": 1.0, "tokens_in": 100, "created_at": datetime(2026, 1, 15)}
        rec["_id"] = ObjectId()
        mongo_access.prompt_db.insert_one(rec)
        doc_tracker.track("prompt", rec["_id"])

        # Requête pour un mois différent, sans enregistrement
        period_start = datetime(2026, 8, 1)
        period_end = datetime(2026, 9, 1)
        combined = crud._get_combined_usage([user_email], period_start, period_end)

        # Devrait renvoyer une liste vide
        assert len(combined) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
