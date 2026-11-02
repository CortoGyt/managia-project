"""
Tests de GroupService._valider_membres : dédoublonnage dans l'ordre, refus des inexistants et des autres
organismes (404, liste dans l'ordre), liste vide, identifiant invalide (400). Le comportement est resté identique
après le remplacement des compréhensions par des boucles for (style du projet).
"""

import pytest
from app.services.group_service import GroupService
from bson import ObjectId
from fastapi import HTTPException


class FausseCollectionUtilisateurs:
    def __init__(self, utilisateurs):
        self.utilisateurs = utilisateurs

    def find(self, filtre, projection=None):
        voulus = filtre["_id"]["$in"]
        return [u for u in self.utilisateurs if u["_id"] in voulus]


ORG = ObjectId()
AUTRE_ORG = ObjectId()


def _service_groupes(utilisateurs):
    service = GroupService.__new__(GroupService)
    service.users_col = FausseCollectionUtilisateurs(utilisateurs)
    return service


class TestValidationDesMembres:
    def test_dedoublonne_en_gardant_l_ordre(self):
        a, b = ObjectId(), ObjectId()
        service = _service_groupes([{"_id": a, "organism_id": ORG}, {"_id": b, "organism_id": ORG}])

        resultat = service._valider_membres(ORG, [str(a), str(b), str(a)])

        assert resultat == [str(a), str(b)]

    def test_liste_vide(self):
        assert _service_groupes([])._valider_membres(ORG, []) == []

    def test_refuse_les_inexistants_et_les_autres_organismes_dans_l_ordre(self):
        a, autre_org, absent = ObjectId(), ObjectId(), ObjectId()
        service = _service_groupes([{"_id": a, "organism_id": ORG}, {"_id": autre_org, "organism_id": AUTRE_ORG}])

        with pytest.raises(HTTPException) as erreur:
            service._valider_membres(ORG, [str(a), str(autre_org), str(absent)])

        assert erreur.value.status_code == 404
        assert erreur.value.detail.endswith(f"{autre_org}, {absent}")

    def test_identifiant_invalide(self):
        with pytest.raises(HTTPException) as erreur:
            _service_groupes([])._valider_membres(ORG, ["pas-un-objectid"])

        assert erreur.value.status_code == 400
