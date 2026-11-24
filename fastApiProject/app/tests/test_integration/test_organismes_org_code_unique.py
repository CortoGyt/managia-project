"""
Tests d'intégration : un org_code déjà pris par un autre organisme est refusé
en 409, à la création comme à la modification, avec ou sans l'index unique_org_code.

Avant le correctif :
- la modification vers un code pris répondait 500 « Erreur de base de données » (DuplicateKeyError attrapée
  comme une erreur MongoDB quelconque) ;
- sans l'index, la création et la modification laissaient passer le doublon.
Les organismes sont insérés directement en base : le test ne dépend pas de la création des préférences.
"""

from datetime import datetime, timezone
from uuid import uuid4

NOM_INDEX = "unique_org_code"


def _code() -> str:
    return f"UNIQ{uuid4().hex[:6].upper()}"


def _creer_organisme(mongo_access, suivi_documents, org_code: str) -> str:
    resultat = mongo_access.organismes_collection.insert_one(
        {
            "nom": f"Organisme {org_code}",
            "adresse": "1 rue du Test",
            "ville": "Paris",
            "code_postal": "75001",
            "contact": "contact@test.org",
            "org_code": org_code,
            "created_at": datetime.now(timezone.utc),
        }
    )
    suivi_documents.suivre_document("organismes", resultat.inserted_id)
    return str(resultat.inserted_id)


def _entetes(tokens_de_connexion) -> dict:
    return {"Authorization": f"Bearer {tokens_de_connexion['superadmin']}"}


def _corps_creation(org_code: str) -> dict:
    return {
        "nom": f"Nouveau {org_code}",
        "adresse": "2 rue du Test",
        "ville": "Lyon",
        "code_postal": "69001",
        "contact": "nouveau@test.org",
        "org_code": org_code,
    }


class TestUniciteDuCodeOrganisme:
    def test_modification_vers_un_code_deja_pris_repond_409(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        code_a, code_b = _code(), _code()
        _creer_organisme(mongo_access, suivi_documents, code_a)
        id_b = _creer_organisme(mongo_access, suivi_documents, code_b)

        reponse = client.put(f"/organismes/{id_b}", json={"org_code": code_a}, headers=_entetes(tokens_de_connexion))

        assert reponse.status_code == 409, reponse.text
        assert code_a in reponse.text
        organisme_b = mongo_access.organismes_collection.find_one({"org_code": code_b})
        assert organisme_b is not None, "l'organisme B doit avoir gardé son code"

    def test_modification_en_gardant_son_propre_code_reste_possible(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Pas de faux positif : renvoyer son propre org_code avec d'autres champs ne doit pas être refusé."""
        code = _code()
        identifiant = _creer_organisme(mongo_access, suivi_documents, code)

        reponse = client.put(
            f"/organismes/{identifiant}",
            json={"org_code": code, "ville": "Lyon"},
            headers=_entetes(tokens_de_connexion),
        )

        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["ville"] == "Lyon"

    def test_doublon_refuse_meme_sans_l_index(self, client, tokens_de_connexion, mongo_access, suivi_documents):
        """Le contrôle applicatif tient seul : l'index est supprimé le temps du test, puis recréé."""
        organismes = mongo_access.organismes_collection
        code_a, code_b = _code(), _code()
        _creer_organisme(mongo_access, suivi_documents, code_a)
        id_b = _creer_organisme(mongo_access, suivi_documents, code_b)

        if NOM_INDEX in organismes.index_information():
            organismes.drop_index(NOM_INDEX)
        try:
            modification = client.put(f"/organismes/{id_b}", json={"org_code": code_a}, headers=_entetes(tokens_de_connexion))
            creation = client.post("/organismes/", json=_corps_creation(code_a), headers=_entetes(tokens_de_connexion))

            assert modification.status_code == 409, modification.text
            assert creation.status_code == 409, creation.text
        finally:
            # Retire les doublons éventuels (cas d'échec) avant de recréer l'index
            organismes.delete_many({"org_code": {"$in": [code_a, code_b]}})
            organismes.create_index("org_code", unique=True, name=NOM_INDEX)
