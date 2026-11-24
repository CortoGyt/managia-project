"""
Tests de caractérisation de ReglagesService : obtenir_globaux, obtenir_surcharges et mettre_a_jour_surcharges gardent le même
comportement après le remplacement de leurs compréhensions par des boucles for (style du projet).
"""

from app.models.reglages_model import ReglagesOrganismeUpdate
from app.services.reglages_service import ReglagesService


class FauxCrudReglages:
    def __init__(self, globaux=None, organisme=None):
        self.globaux = globaux
        self.organisme = organisme
        self.modifications = []

    def obtenir_globaux(self):
        return self.globaux

    def obtenir_organisme(self, organism_id):
        return self.organisme

    def organisme_existe(self, organism_id):
        return True

    def modifier(self, id_document, a_definir, a_retirer, par):
        self.modifications.append((id_document, a_definir, a_retirer, par))


def _service_reglages(**kwargs):
    service = ReglagesService.__new__(ReglagesService)
    service.crud = FauxCrudReglages(**kwargs)
    return service


class TestReglages:
    def test_les_globaux_ignorent_les_champs_inconnus_et_gardent_les_defauts(self):
        service = _service_reglages(globaux={"_id": "global", "marge_bp": 500, "updated_by": "x", "inconnu": 1})

        resultat = service.obtenir_globaux()

        assert resultat.marge_bp == 500
        assert resultat.taux_usd_eur_micros == 900_000
        assert resultat.plafond_organisme_centimes == 2_000

    def test_les_surcharges_ne_gardent_que_les_champs_definis(self):
        service = _service_reglages(
            organisme={"_id": "organisme:o1", "marge_bp": 0, "plafond_utilisateur_centimes": None, "autre": 1}
        )

        assert service.obtenir_surcharges("o1") == {"marge_bp": 0}

    def test_la_modification_separe_champs_a_definir_et_a_retirer(self):
        service = _service_reglages(organisme={"marge_bp": 500})
        modification = ReglagesOrganismeUpdate(marge_bp=500, plafond_organisme_centimes=None)

        resultat = service.mettre_a_jour_surcharges("o1", modification, "admin@test.fr")

        assert service.crud.modifications == [
            ("organisme:o1", {"marge_bp": 500}, ["plafond_organisme_centimes"], "admin@test.fr")
        ]
        assert resultat == {"marge_bp": 500}
