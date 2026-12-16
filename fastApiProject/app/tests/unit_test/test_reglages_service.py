"""Tests unitaires du service des réglages : valeurs par défaut, héritage et modification partielle.

Le CRUD est remplacé par un faux, aucune base n'est utilisée.
"""

import pytest
from app.models.reglages_model import (
    ID_DOCUMENT_GLOBAL,
    MARGE_BP_DEFAUT,
    PLAFOND_ORGANISME_CENTIMES_DEFAUT,
    ReglagesGlobauxUpdate,
    ReglagesOrganismeUpdate,
    id_document_organisme,
)
from app.services.base import ServiceBase
from app.services.reglages_service import ReglagesService
from pydantic import ValidationError


class CrudFactice:
    def __init__(self):
        self.documents = {}
        self.organismes = {"org-1"}

    def obtenir_globaux(self):
        return self.documents.get(ID_DOCUMENT_GLOBAL)

    def obtenir_organisme(self, organism_id):
        return self.documents.get(id_document_organisme(organism_id))

    def modifier(self, id_document, a_definir, a_retirer, par):
        document = self.documents.setdefault(id_document, {"_id": id_document})
        document.update(a_definir)
        for champ in a_retirer:
            document.pop(champ, None)
        document["updated_by"] = par
        return document

    def organisme_existe(self, organism_id):
        return organism_id in self.organismes


@pytest.fixture
def crud(monkeypatch):
    faux_crud = CrudFactice()
    monkeypatch.setattr(ServiceBase, "__init__", lambda self: None)
    monkeypatch.setattr("app.services.reglages_service.ReglagesCRUD", lambda: faux_crud)
    return faux_crud


@pytest.fixture
def service(crud):
    return ReglagesService()


class TestGlobaux:

    def test_modification_vide_n_ecrit_rien(self, service, crud):
        service.mettre_a_jour_globaux(ReglagesGlobauxUpdate(), "super@example.com")
        assert crud.documents == {}


class TestSurchargesEtEffectifs:

    def test_champ_non_envoye_ne_change_pas(self, service):
        service.mettre_a_jour_surcharges("org-1", ReglagesOrganismeUpdate(marge_bp=3_000), "s@example.com")
        service.mettre_a_jour_surcharges("org-1", ReglagesOrganismeUpdate(plafond_utilisateur_centimes=100), "s@example.com")
        assert service.obtenir_surcharges("org-1") == {"marge_bp": 3_000, "plafond_utilisateur_centimes": 100}

    def test_sans_organisme_les_valeurs_globales_s_appliquent(self, service):
        assert service.obtenir_effectifs(None).plafond_organisme_centimes == PLAFOND_ORGANISME_CENTIMES_DEFAUT

    def test_les_surcharges_d_un_organisme_ne_touchent_pas_un_autre(self, service, crud):
        crud.organismes.add("org-2")
        service.mettre_a_jour_surcharges("org-1", ReglagesOrganismeUpdate(marge_bp=3_000), "s@example.com")
        assert service.obtenir_effectifs("org-1").marge_bp == 3_000
        assert service.obtenir_effectifs("org-2").marge_bp == MARGE_BP_DEFAUT


class TestValidation:

    def test_marge_negative_refusee(self):
        with pytest.raises(ValidationError):
            ReglagesGlobauxUpdate(marge_bp=-1)

    def test_plafond_negatif_refuse(self):
        with pytest.raises(ValidationError):
            ReglagesOrganismeUpdate(plafond_organisme_centimes=-5)

    def test_champ_inconnu_refuse(self):
        with pytest.raises(ValidationError):
            ReglagesOrganismeUpdate(taux_usd_eur_micros=900_000)
