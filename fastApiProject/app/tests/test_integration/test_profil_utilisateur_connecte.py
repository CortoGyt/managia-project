"""
Test d'intégration : profil de l'utilisateur connecté (GET /users/users/me).

Bilan de couverture du 11/12/2026 : la route n'était jamais appelée par les tests, alors que le front
l'appelle à chaque chargement de page (contrôle de session withauth, contexte utilisateur).
"""
from datetime import datetime, timezone

from bson import ObjectId

MOT_DE_PASSE = "MotDePasseTest123!"  # pragma: allowlist secret


def _connecter(client, email):
    reponse = client.post("/auth/token", data={"username": email, "password": MOT_DE_PASSE})
    assert reponse.status_code == 200, reponse.text


class TestProfilUtilisateurConnecte:
    def test_profil_enrichi_du_nom_de_l_organisme_et_des_groupes(
        self, client, fabrique_utilisateur_en_base, fabrique_groupe_en_base, mongo_access, suivi_documents
    ):
        organisme = mongo_access.organismes_collection.insert_one({
            "nom": "Organisme Profil Test",
            "adresse": "1 rue du Test",
            "ville": "Testville",
            "code_postal": "00000",
            "contact": "contact@profil.test",
            "org_code": f"PROF{ObjectId()}",
            "created_at": datetime.now(timezone.utc),
        })
        suivi_documents.suivre_document("organismes", organisme.inserted_id)
        utilisateur = fabrique_utilisateur_en_base(password=MOT_DE_PASSE, organism_id=organisme.inserted_id)
        id_utilisateur = str(utilisateur["_id"])
        groupe_a = fabrique_groupe_en_base(name="Groupe Profil A", organism_id=organisme.inserted_id, membres=[id_utilisateur])
        groupe_b = fabrique_groupe_en_base(name="Groupe Profil B", organism_id=organisme.inserted_id, membres=[id_utilisateur])
        fabrique_groupe_en_base(name="Groupe Profil Sans Lui", organism_id=organisme.inserted_id, membres=[])

        _connecter(client, utilisateur["email"])
        reponse = client.get("/users/users/me")

        assert reponse.status_code == 200, reponse.text
        profil = reponse.json()
        assert profil["email"] == utilisateur["email"]
        assert profil["organism_id"] == str(organisme.inserted_id)
        assert profil["organism_name"] == "Organisme Profil Test"
        assert sorted(profil["group_names"]) == ["Groupe Profil A", "Groupe Profil B"]
        assert sorted(profil["group_ids"]) == sorted([str(groupe_a["_id"]), str(groupe_b["_id"])])
        assert "hashed_password" not in profil

    def test_profil_sans_organisme_ni_groupe(self, client, fabrique_utilisateur_en_base):
        utilisateur = fabrique_utilisateur_en_base(password=MOT_DE_PASSE)

        _connecter(client, utilisateur["email"])
        reponse = client.get("/users/users/me")

        assert reponse.status_code == 200, reponse.text
        profil = reponse.json()
        assert profil["organism_name"] is None
        assert profil["group_names"] == []
        assert profil["group_ids"] == []

    def test_profil_refuse_sans_connexion(self, client):
        reponse = client.get("/users/users/me")

        assert reponse.status_code == 401, reponse.text
