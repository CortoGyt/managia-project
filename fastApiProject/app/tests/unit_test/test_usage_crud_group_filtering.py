"""
Options de filtre de la page d'usage (UsageCRUD.obtenir_options_hierarchie) : chaque utilisateur porte
les identifiants de ses groupes dans group_ids.

Les groupes stockent leurs membres par identifiant d'utilisateur : c'est par l'identifiant, et non par
l'e-mail, que les groupes d'un utilisateur sont retrouvés. Le front s'en sert pour filtrer la liste des
utilisateurs quand un groupe est sélectionné.
"""

import uuid

import pytest
from app.crud.usage_crud import UsageCRUD
from bson import ObjectId


def _organisme_avec_un_groupe(mongo, suivi_documents, nombre_de_membres):
    """Crée un organisme, ses Formés et un groupe qui les contient ; tout est suivi pour le nettoyage.

    Renvoie (identifiant de l'organisme, identifiant du groupe, e-mails des membres).
    """
    suffixe = uuid.uuid4().hex[:8]
    organisme_id = ObjectId()
    mongo.organismes_collection.insert_one(
        {"_id": organisme_id, "nom": "Organisme usage", "org_code": f"USAGE{suffixe.upper()}"}
    )
    suivi_documents.suivre_document("organismes", organisme_id)

    identifiants = []
    emails = []
    for numero in range(nombre_de_membres):
        identifiant = ObjectId()
        email = f"membre{numero}.{suffixe}@usage.test"
        mongo.utilisateurs_collection.insert_one({
            "_id": identifiant,
            "email": email,
            "nom": f"Membre{numero}",
            "prenom": "Test",
            "roles": ["Formé"],
            "organism_id": organisme_id,
            "matricule": f"USAGE-{suffixe}-{numero}",
        })
        suivi_documents.suivre_document("utilisateurs", identifiant)
        identifiants.append(str(identifiant))
        emails.append(email)

    groupe_id = ObjectId()
    mongo.groupe_collection.insert_one(
        {"_id": groupe_id, "name": "Groupe usage", "organism_id": organisme_id, "membres": identifiants}
    )
    suivi_documents.suivre_document("groupe", groupe_id)
    return organisme_id, groupe_id, emails


def _entree_utilisateur(resultat, email):
    """Entrée de type « user » dont l'identifiant est l'e-mail donné."""
    for filtre in resultat["available_filters"]:
        if filtre.get("type") == "user" and filtre["id"] == email:
            return filtre
    raise AssertionError(f"{email} absent des filtres")


@pytest.mark.usage
class TestFiltrageParGroupeDeLaConsommation:

    def test_les_options_de_l_admin_renseignent_les_groupes(self, mongo_access_session, suivi_documents):
        organisme_id, groupe_id, emails = _organisme_avec_un_groupe(mongo_access_session, suivi_documents, 2)

        resultat = UsageCRUD().obtenir_options_hierarchie(
            current_user_email="admin@usage.test",
            current_user_roles=["Admin"],
            current_user_organism_id=str(organisme_id),
        )

        for email in emails:
            assert _entree_utilisateur(resultat, email)["group_ids"] == [str(groupe_id)], email

    def test_les_options_du_superadmin_renseignent_les_groupes(self, mongo_access_session, suivi_documents):
        _, groupe_id, emails = _organisme_avec_un_groupe(mongo_access_session, suivi_documents, 1)

        resultat = UsageCRUD().obtenir_options_hierarchie(
            current_user_email="superadmin@usage.test",
            current_user_roles=["SuperAdmin"],
            current_user_organism_id=None,
        )

        assert _entree_utilisateur(resultat, emails[0])["group_ids"] == [str(groupe_id)]
