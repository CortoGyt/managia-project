"""
Tests d'intégration : portée (scoping) du rôle Formateur sur /users/management/*.

AVANT CE FIX : _verifier_permission_gestion (et obtenir_utilisateur_gere) comparaient un
champ `group_id` qui n'existe plus sur le document utilisateur depuis la refonte
multi-groupes (l'appartenance passe désormais par group_db.membres[]). Les deux
côtés de la comparaison valaient donc toujours None, et le contrôle de portée du
Formateur ne bloquait plus jamais rien : un Formateur pouvait consulter, modifier,
désactiver ou supprimer n'importe quel Formé/Formateur de n'importe quel organisme,
et même en créer un dans un organisme qui n'est pas le sien en fournissant
simplement un organism_id valide dans la requête.

Ces tests vérifient que :
1. Un Formateur garde l'accès à un utilisateur de son propre groupe/organisme.
2. Un Formateur est bloqué sur un utilisateur du même organisme mais d'un AUTRE groupe.
3. Un Formateur est bloqué s'il tente de créer un utilisateur dans un AUTRE organisme.
4. Un Formateur peut toujours créer un utilisateur dans son PROPRE organisme.
"""

from datetime import timedelta

from app.auth.oauth2 import creer_token_acces


def _formateur_headers(email: str) -> dict:
    token = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {token}"}


class TestPerimetreDeGestionDuFormateur:
    def test_formateur_accede_a_un_utilisateur_de_son_groupe(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, fabrique_groupe_en_base
    ):
        org = db_organisme_factory(org_code="FMTSCOPE1")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])
        formé = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])
        fabrique_groupe_en_base(
            organism_id=org["_id"],
            membres=[str(formateur["_id"]), str(formé["_id"])],
        )
        headers = _formateur_headers(formateur["email"])

        get_resp = client.get(f"/users/management/user/{formé['email']}", headers=headers)
        assert get_resp.status_code == 200, get_resp.text

        update_resp = client.put(
            f"/users/management/update/{formé['email']}",
            json={"roles": ["Formé"]},
            headers=headers,
        )
        assert update_resp.status_code in (200, 204), update_resp.text

    def test_formateur_n_accede_pas_a_un_utilisateur_d_un_autre_groupe_du_meme_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, fabrique_groupe_en_base
    ):
        org = db_organisme_factory(org_code="FMTSCOPE2")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])
        other_group_formé = fabrique_utilisateur_en_base(roles=["Formé"], organism_id=org["_id"])

        # Le formateur a bien un groupe, mais la cible n'y est PAS (groupe différent).
        fabrique_groupe_en_base(organism_id=org["_id"], membres=[str(formateur["_id"])])
        fabrique_groupe_en_base(organism_id=org["_id"], membres=[str(other_group_formé["_id"])])

        headers = _formateur_headers(formateur["email"])

        get_resp = client.get(f"/users/management/user/{other_group_formé['email']}", headers=headers)
        assert get_resp.status_code == 403, get_resp.text

        update_resp = client.put(
            f"/users/management/update/{other_group_formé['email']}",
            json={"roles": ["Formé"]},
            headers=headers,
        )
        assert update_resp.status_code == 403, update_resp.text

        deactivate_resp = client.put(
            f"/users/management/update/{other_group_formé['email']}",
            json={"is_active": False},
            headers=headers,
        )
        assert deactivate_resp.status_code == 403, deactivate_resp.text

        delete_resp = client.delete(f"/users/management/delete/{other_group_formé['email']}", headers=headers)
        assert delete_resp.status_code == 403, delete_resp.text

    def test_formateur_ne_peut_pas_creer_d_utilisateur_dans_un_autre_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, suivi_documents
    ):
        own_org = db_organisme_factory(org_code="FMTSCOPE3A")
        other_org = db_organisme_factory(org_code="FMTSCOPE3B")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=own_org["_id"])
        headers = _formateur_headers(formateur["email"])

        response = client.post(
            "/users/management/create",
            json={
                "email": f"cross_org_{other_org['_id']}@test.com",
                "nom": "Test",
                "prenom": "CrossOrg",
                "roles": ["Formé"],
                "organism_id": str(other_org["_id"]),
            },
            headers=headers,
        )

        assert response.status_code == 403, response.text
        if response.status_code == 201:
            # Filet de sécurité : si jamais la création passait, la nettoyer quand même.
            created_id = response.json().get("id") or response.json().get("_id")
            if created_id:
                suivi_documents.suivre_document("utilisateurs", created_id)

    def test_formateur_peut_creer_un_utilisateur_dans_son_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory, suivi_documents
    ):
        org = db_organisme_factory(org_code="FMTSCOPE4")
        formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])
        headers = _formateur_headers(formateur["email"])
        new_email = f"same_org_{org['_id']}@test.com"

        response = client.post(
            "/users/management/create",
            json={
                "email": new_email,
                "nom": "Test",
                "prenom": "SameOrg",
                "roles": ["Formé"],
                "organism_id": str(org["_id"]),
            },
            headers=headers,
        )

        assert response.status_code in (200, 201), response.text
        created_id = response.json().get("id") or response.json().get("_id")
        if created_id:
            suivi_documents.suivre_document("utilisateurs", created_id)
