"""
Tests de compatibilité rétroactive : organismes anciens sans champs légaux.
Vérifie que Organisme se charge correctement avec tous champs légaux à None.
"""

import pytest
from app.models.organismes_model import Organisme


@pytest.mark.integration
class TestCompatibiliteDesInfosLegalesDesOrganismes:
    """Tests de compatibilité backward pour les champs infos légales."""

    def test_un_ancien_organisme_sans_champs_legaux_se_charge_sans_erreur(self, db_organisme_factory, mongo_access):
        """Organisme ancien (sans champs légaux) se charge sans erreur."""
        # Crée un organisme sans champs légaux via db_organisme_factory
        # La factory insère directement en MongoDB sans champs légaux
        old_org_doc = db_organisme_factory(nom="OldOrg_NoLegal", org_code="OLDORG")

        # Relis le document brut de MongoDB
        org_id = old_org_doc.get("_id")
        doc = mongo_access.organismes_collection.find_one({"_id": org_id})

        assert doc is not None
        # Document n'a PAS de champs légaux
        assert "siren" not in doc or doc.get("siren") is None
        assert "iban" not in doc or doc.get("iban") is None
        assert "pays" not in doc or doc.get("pays") is None

        # Convertir l'ObjectId en string pour le modèle Pydantic
        doc_for_model = doc.copy()
        doc_for_model["_id"] = str(doc_for_model["_id"])

        # Charger le modèle Pydantic : doit réussir sans erreur
        organisme = Organisme(**doc_for_model)

        # Vérifier que tous les champs légaux sont None ou absents
        assert organisme.siren is None
        assert organisme.iban is None
        assert organisme.bic is None
        assert organisme.tva_intracom is None
        assert organisme.forme_juridique is None
        assert organisme.pays is None
