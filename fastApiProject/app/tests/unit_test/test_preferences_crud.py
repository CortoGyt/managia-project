"""
Tests du CRUD des préférences d'organisme (sur la base de test).

Chaque test utilise un identifiant d'organisme neuf (fixture id_organisme_de_test) : aucune préférence
partagée n'est touchée, et la fixture preference_nettoyee supprime celle du test à la fin.
"""

import json
from datetime import datetime
from pathlib import Path

import pytest
from app.crud.preferences_crud import preferences_crud

FICHIER_MODELES = Path(__file__).resolve().parents[2] / "connector" / "models_config.json"


@pytest.fixture
def preference_nettoyee(mongo_access, id_organisme_de_test):
    """Supprime la préférence de l'organisme du test après le test, même s'il échoue."""
    yield
    mongo_access.preference_collection.delete_one({"organism_id": id_organisme_de_test})


def _modeles_par_defaut():
    """Modèles par défaut de models_config.json, dans l'ordre du fichier."""
    configuration = json.loads(FICHIER_MODELES.read_text(encoding="utf-8"))
    modeles = []
    for liste in configuration["defaults"].values():
        modeles.extend(liste)
    return modeles


@pytest.mark.preferences
@pytest.mark.usefixtures("preference_nettoyee")
class TestCrudDesPreferences:

    def test_creation_d_une_preference(self, id_organisme_de_test):
        modeles = ["mistral-small", "gpt-4o-mini"]

        resultat = preferences_crud.creer_ou_mettre_a_jour_preference(id_organisme_de_test, modeles)

        assert resultat["organism_id"] == str(id_organisme_de_test)
        assert resultat["allowed_models"] == modeles
        assert isinstance(resultat["created_at"], datetime)
        assert isinstance(resultat["updated_at"], datetime)

    def test_modification_d_une_preference_existante(self, id_organisme_de_test):
        preferences_crud.creer_ou_mettre_a_jour_preference(id_organisme_de_test, ["mistral"])
        nouveaux_modeles = ["mistral-small", "gpt-4o-mini", "dall-e-3"]

        resultat = preferences_crud.creer_ou_mettre_a_jour_preference(id_organisme_de_test, nouveaux_modeles)

        assert resultat["allowed_models"] == nouveaux_modeles

    def test_lecture_d_une_preference_inexistante(self, id_organisme_de_test):
        assert preferences_crud.obtenir_preference(id_organisme_de_test) is None

    @pytest.mark.asyncio
    async def test_modeles_autorises_par_defaut_si_absents(self, id_organisme_de_test):
        resultat = await preferences_crud.obtenir_modeles_autorises_organisme(id_organisme_de_test)

        assert resultat == _modeles_par_defaut()
