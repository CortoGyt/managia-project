"""
Tests de UserService, sans base de données :

- _formater_utilisateur : normalisation des rôles ;
- obtenir_utilisateurs_accessibles_enrichis : nom d'organisme, noms et identifiants de groupes, can_manage.
"""

from app.models.users_model import UserDisplay
from app.services.user_service import UserService
from bson import ObjectId


def _service():
    return UserService.__new__(UserService)


class TestNormalisationDesRoles:
    def test_les_roles_sont_normalises_en_conservant_l_ordre(self):
        document = {
            "_id": ObjectId(),
            "email": "formateur@test.fr",
            "hashed_password": "hash",  # pragma: allowlist secret
            "is_active": True,
            "roles": ["formateur", "ADMIN", "Formé"],
        }

        resultat = _service()._formater_utilisateur(document)

        assert resultat.roles == ["Formateur", "Admin", "Formé"]


class FausseCollectionOrganismes:
    def __init__(self, organismes):
        self.organismes = organismes

    def find(self, filtre):
        voulus = filtre["_id"]["$in"]
        trouves = []
        for organisme in self.organismes:
            if organisme["_id"] in voulus:
                trouves.append(organisme)
        return trouves


class FausseCollectionGroupes:
    def __init__(self, groupes):
        self.groupes = groupes

    def find(self, filtre):
        return list(self.groupes)


class FauxCrudUtilisateurs:
    def __init__(self, document):
        self.document = document

    def obtenir_utilisateur_par_email(self, email):
        return self.document


def _utilisateur(identifiant, organisme=None):
    return UserDisplay(
        id=str(identifiant),
        email=f"{identifiant}@test.fr",
        is_active=True,
        roles=["Formé"],
        organism_id=str(organisme) if organisme else None,
    )


class TestUtilisateursEnrichis:
    def test_organismes_groupes_et_can_manage(self):
        org_a = ObjectId()
        org_b = ObjectId()
        u1, u2, u3, u4 = ObjectId(), ObjectId(), ObjectId(), ObjectId()
        g1, g2 = ObjectId(), ObjectId()
        admin = ObjectId()

        service = _service()
        service.crud = FauxCrudUtilisateurs({"_id": admin, "roles": ["Admin"]})
        service.obtenir_utilisateurs_accessibles = lambda email: [
            _utilisateur(u1, org_a),
            _utilisateur(u2, org_a),
            _utilisateur(u3, org_b),
            _utilisateur(u4),
        ]
        collections = {
            "organismes_db": FausseCollectionOrganismes([{"_id": org_a, "nom": "Organisme A"}, {"_id": org_b}]),
            "group_db": FausseCollectionGroupes(
                [
                    {"_id": g1, "name": "Groupe 1", "membres": [u1, u2]},
                    {"_id": g2, "name": "Groupe 2", "membres": [u1]},
                ]
            ),
        }
        service.obtenir_collection = collections.__getitem__

        resultat = service.obtenir_utilisateurs_accessibles_enrichis("admin@test.fr")

        par_id = {}
        identifiants = []
        for utilisateur in resultat:
            par_id[utilisateur.id] = utilisateur
            identifiants.append(utilisateur.id)
        assert identifiants == [str(u1), str(u2), str(u3), str(u4)]

        assert par_id[str(u1)].organism_name == "Organisme A"
        assert par_id[str(u1)].group_names == ["Groupe 1", "Groupe 2"]
        assert par_id[str(u1)].group_ids == [str(g1), str(g2)]
        assert par_id[str(u2)].group_names == ["Groupe 1"]
        assert par_id[str(u2)].group_ids == [str(g1)]

        assert par_id[str(u3)].organism_name == "Inconnu"
        assert par_id[str(u3)].group_names == []
        assert par_id[str(u3)].group_ids == []

        assert par_id[str(u4)].organism_name is None
        for utilisateur in resultat:
            assert utilisateur.can_manage is True, utilisateur.id
