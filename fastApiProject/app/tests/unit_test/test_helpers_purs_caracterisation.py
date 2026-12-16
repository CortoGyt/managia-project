"""
Tests de caractérisation de cinq helpers purs, sans base de données :

- construire_trace_audit (core/audit.py) : mise en forme des détails ;
- BaseCRUD._serialiser (crud/base_crud.py) : admin_ids ObjectId -> str ;
- ServiceBase._serialiser_document (services/base/service_base.py) : tableaux d'ID ObjectId -> str ;
- UsageCRUD._bornes_du_mois (crud/usage_crud.py) : bornes d'un mois 'AAAA-MM' ;
- ReglagesCRUD.modifier (crud/reglages_crud.py) : construction de l'opération $unset.
"""

from datetime import datetime, timezone

import pytest
from app.core.audit import AuditAction, AuditResult, construire_trace_audit
from app.crud.base_crud import BaseCRUD
from app.crud.reglages_crud import ReglagesCRUD
from app.crud.usage_crud import UsageCRUD
from app.services.base.service_base import ServiceBase
from bson import ObjectId


class TestJournalAudit:
    def test_les_details_sont_mis_en_forme_dans_l_ordre(self):
        message = construire_trace_audit(
            action=AuditAction.USER_CREATE,
            actor_email="admin@org.com",
            target="nouveau@org.com",
            details={"role": "Formateur", "groupe": "Groupe1", "nombre": 3},
            result=AuditResult.SUCCESS,
        )

        assert message == (
            "[AUDIT] USER_CREATE | Acteur : admin@org.com | Cible : nouveau@org.com"
            " | Détails : role=Formateur | groupe=Groupe1 | nombre=3 | Résultat : SUCCESS"
        )

    def test_sans_details_la_partie_details_est_absente(self):
        message = construire_trace_audit(action=AuditAction.USER_CREATE, actor_email="admin@org.com")

        assert message == "[AUDIT] USER_CREATE | Acteur : admin@org.com | Résultat : SUCCESS"


class TestSerialisationDesIdentifiants:
    def test_base_crud_convertit_les_admin_ids_et_laisse_les_chaines(self):
        premier = ObjectId()
        identifiant = ObjectId()
        crud = BaseCRUD.__new__(BaseCRUD)
        document = {"_id": identifiant, "admin_ids": [premier, "deja-une-chaine"]}

        resultat = crud._serialiser(document)

        assert resultat["admin_ids"] == [str(premier), "deja-une-chaine"]
        assert resultat["_id"] == str(identifiant)

    def test_base_crud_laisse_une_liste_vide(self):
        crud = BaseCRUD.__new__(BaseCRUD)

        assert crud._serialiser({"admin_ids": []}) == {"admin_ids": []}

    def test_base_crud_accepte_none(self):
        crud = BaseCRUD.__new__(BaseCRUD)

        assert crud._serialiser(None) is None

    def test_service_base_convertit_les_tableaux_d_identifiants(self):
        membre = ObjectId()
        admin = ObjectId()
        service = ServiceBase.__new__(ServiceBase)
        document = {"membres": [membre, "autre"], "admin_ids": [admin], "nom": "groupe"}

        resultat = service._serialiser_document(document)

        assert resultat == {"membres": [str(membre), "autre"], "admin_ids": [str(admin)], "nom": "groupe"}


class TestBornesDuMois:
    @pytest.mark.parametrize(
        ("mois", "debut", "fin"),
        [
            ("2026-03", datetime(2026, 3, 1, tzinfo=timezone.utc), datetime(2026, 4, 1, tzinfo=timezone.utc)),
            ("2026-12", datetime(2026, 12, 1, tzinfo=timezone.utc), datetime(2027, 1, 1, tzinfo=timezone.utc)),
            ("2026-01", datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2026, 2, 1, tzinfo=timezone.utc)),
        ],
    )
    def test_bornes_d_un_mois(self, mois, debut, fin):
        assert UsageCRUD._bornes_du_mois(mois) == (debut, fin)

    @pytest.mark.parametrize("mois", [None, ""])
    def test_sans_mois_les_bornes_sont_vides(self, mois):
        assert UsageCRUD._bornes_du_mois(mois) == (None, None)

    @pytest.mark.parametrize("mois", ["2026", "abc-12", "2026-03-01"])
    def test_un_mois_mal_forme_leve_une_value_error(self, mois):
        with pytest.raises(ValueError):
            UsageCRUD._bornes_du_mois(mois)


class _FausseCollection:
    def __init__(self):
        self.appels = []

    def find_one_and_update(self, filtre, operation, **options):
        self.appels.append((filtre, operation, options))
        return {"_id": filtre["_id"]}


class TestOperationDeReglages:
    def test_les_champs_a_retirer_deviennent_un_unset(self):
        crud = ReglagesCRUD.__new__(ReglagesCRUD)
        crud.db = _FausseCollection()

        crud.modifier("global", {"plafond": 5}, ["ancien_a", "ancien_b"], "admin@org.com")

        _, operation, options = crud.db.appels[0]
        assert operation["$unset"] == {"ancien_a": "", "ancien_b": ""}
        assert operation["$set"]["plafond"] == 5
        assert operation["$set"]["updated_by"] == "admin@org.com"
        assert options["upsert"] is True

    def test_sans_champ_a_retirer_il_n_y_a_pas_de_unset(self):
        crud = ReglagesCRUD.__new__(ReglagesCRUD)
        crud.db = _FausseCollection()

        crud.modifier("global", {"plafond": 5}, [], "admin@org.com")

        _, operation, _ = crud.db.appels[0]
        assert "$unset" not in operation
