"""
Tests unitaires du filtrage par date dans usage_crud._obtenir_usage_combine().

Les lignes sont lues dans le registre de consommation (consommation_db) ; le filtre
period_start/period_end porte sur le champ created_at, borne de début incluse et
borne de fin exclue.
"""

import uuid
from datetime import datetime

import pytest
from app.crud.usage_crud import UsageCRUD
from app.models.consommation_model import (
    LigneConsommation,
    StatutConsommation,
    StatutCout,
    TypeConsommation,
)

USD = 1_000_000


def semer(mongo_access, user_email, modele, created_at, type_ligne=TypeConsommation.TEXT):
    mongo_access.consommation_collection.insert_one(
        LigneConsommation(
            organism_id=None,
            user_email=user_email,
            type=type_ligne,
            modelused=modele,
            tokens_in=100,
            tokens_out=50,
            statut=StatutConsommation.FINALISEE,
            cout_statut=StatutCout.FOURNI,
            cost_usd_micros=USD,
            request_id=uuid.uuid4().hex,
            created_at=created_at,
            finalisee_at=created_at,
        ).model_dump()
    )


def modeles(combined):
    resultat = []
    for item in combined:
        resultat.append(item["modelused"])
    return sorted(resultat)


@pytest.fixture
def registre(mongo_access):
    """Nettoie les lignes des adresses de test avant et après chaque test."""
    collection = mongo_access.consommation_collection
    filtre = {"user_email": {"$regex": "^test_datefilter_"}}
    collection.delete_many(filtre)
    yield mongo_access
    collection.delete_many(filtre)


@pytest.mark.usage
class TestFiltrageParDateDeLaConsommation:
    """Tests du filtrage par plage de dates dans _obtenir_usage_combine()."""

    def test_sans_filtre_de_date_renvoie_tout(self, registre):
        crud = UsageCRUD()
        email = "test_datefilter_none@example.com"
        semer(registre, email, "gpt-4", datetime(2026, 1, 15))
        semer(registre, email, "gpt-3.5", datetime(2026, 3, 10))
        semer(registre, email, "dall-e", datetime(2026, 8, 20), TypeConsommation.IMAGE)

        combined = crud._obtenir_usage_combine([email])

        assert modeles(combined) == ["dall-e", "gpt-3.5", "gpt-4"]

    def test_debut_de_periode_inclut_la_borne(self, registre):
        crud = UsageCRUD()
        email = "test_datefilter_start@example.com"
        semer(registre, email, "janvier", datetime(2026, 1, 15))
        semer(registre, email, "mars", datetime(2026, 3, 10))
        semer(registre, email, "aout", datetime(2026, 8, 20))

        combined = crud._obtenir_usage_combine([email], period_start=datetime(2026, 3, 1))

        assert modeles(combined) == ["aout", "mars"]

    def test_fin_de_periode_exclut_la_borne(self, registre):
        crud = UsageCRUD()
        email = "test_datefilter_end@example.com"
        semer(registre, email, "janvier", datetime(2026, 1, 15))
        semer(registre, email, "mars", datetime(2026, 3, 10))
        semer(registre, email, "aout", datetime(2026, 8, 20))

        combined = crud._obtenir_usage_combine([email], period_end=datetime(2026, 8, 1))

        assert modeles(combined) == ["janvier", "mars"]

    def test_intervalle_complet(self, registre):
        crud = UsageCRUD()
        email = "test_datefilter_both@example.com"
        semer(registre, email, "janvier", datetime(2026, 1, 15))
        semer(registre, email, "mars", datetime(2026, 3, 10))
        semer(registre, email, "mai", datetime(2026, 5, 20))
        semer(registre, email, "aout", datetime(2026, 8, 20))

        combined = crud._obtenir_usage_combine([email], datetime(2026, 3, 1), datetime(2026, 8, 1))

        assert modeles(combined) == ["mai", "mars"]

    def test_filtre_sur_tous_les_types(self, registre):
        """Texte, image et vidéo sont dans la même collection et filtrés de la même façon."""
        crud = UsageCRUD()
        email = "test_datefilter_types@example.com"
        semer(registre, email, "gpt-4", datetime(2026, 3, 15), TypeConsommation.TEXT)
        semer(registre, email, "dall-e", datetime(2026, 3, 20), TypeConsommation.IMAGE)
        semer(registre, email, "video-gen", datetime(2026, 2, 10), TypeConsommation.VIDEO)

        combined = crud._obtenir_usage_combine([email], datetime(2026, 3, 1), datetime(2026, 4, 1))

        types = []
        for item in combined:
            types.append(item["type"])
        assert sorted(types) == ["image", "text"]

    def test_bornes_exactes(self, registre):
        crud = UsageCRUD()
        email = "test_datefilter_exact@example.com"
        debut = datetime(2026, 3, 1, 0, 0, 0)
        fin = datetime(2026, 4, 1, 0, 0, 0)
        semer(registre, email, "au-debut", debut)
        semer(registre, email, "a-la-fin", fin)

        combined = crud._obtenir_usage_combine([email], debut, fin)

        assert modeles(combined) == ["au-debut"]

    def test_aucun_resultat(self, registre):
        crud = UsageCRUD()
        email = "test_datefilter_empty@example.com"
        semer(registre, email, "gpt-4", datetime(2026, 1, 15))

        combined = crud._obtenir_usage_combine([email], datetime(2026, 8, 1), datetime(2026, 9, 1))

        assert combined == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
