"""Effacement des données d'un utilisateur supprimé, vérifié sur une vraie base.

Les tests unitaires de l'effacement utilisent de fausses collections : ils ne peuvent pas
détecter un champ mal nommé. Ici on supprime un vrai utilisateur par l'API et on relit la base.
Un second utilisateur sert de témoin : ses données ne doivent jamais être touchées.
"""

COLLECTIONS_EFFACEES = (
    ("prompt_collection", "prompt"),
    ("image_collection", "image"),
    ("video_collection", "video"),
    ("commentaire_collection", "commentaire"),
)


def _donnees_de(mongo_access, doc_tracker, utilisateur):
    """Crée une ligne de chaque collection rattachée à l'utilisateur, et une session où il est formateur."""
    email = utilisateur["email"]
    for nom_collection, nom_suivi in COLLECTIONS_EFFACEES:
        resultat = getattr(mongo_access, nom_collection).insert_one({"user_email": email, "contenu": "à effacer"})
        doc_tracker.suivre_document(nom_suivi, resultat.inserted_id)

    ligne = mongo_access.consommation_collection.insert_one({"user_email": email, "cout_micros": 1234})
    doc_tracker.suivre_document("consommation", ligne.inserted_id)

    session = mongo_access.sessions_collection.insert_one(
        {"formateur_id": str(utilisateur["_id"]), "formateur_name": f"Nom de {email}"}
    )
    doc_tracker.suivre_document("sessions", session.inserted_id)
    return {"consommation": ligne.inserted_id, "session": session.inserted_id}


def _supprimer_utilisateur_via_api(client, headers_superadmin, utilisateur):
    reponse = client.delete(f"/users/management/delete/{utilisateur['email']}", headers=headers_superadmin)
    assert reponse.status_code == 200, reponse.text


class TestEffacementDonneesUtilisateurSupprime:
    def test_les_donnees_personnelles_de_l_utilisateur_supprime_disparaissent(
        self, client, mongo_access, doc_tracker, db_user_factory, headers_superadmin
    ):
        supprime = db_user_factory()
        _donnees_de(mongo_access, doc_tracker, supprime)

        _supprimer_utilisateur_via_api(client, headers_superadmin, supprime)

        assert mongo_access.utilisateurs_collection.find_one({"_id": supprime["_id"]}) is None
        for nom_collection, _ in COLLECTIONS_EFFACEES:
            restes = getattr(mongo_access, nom_collection).count_documents({"user_email": supprime["email"]})
            assert restes == 0, f"Des données restent dans {nom_collection} après la suppression"

    def test_le_registre_de_consommation_est_conserve_mais_pseudonymise(
        self, client, mongo_access, doc_tracker, db_user_factory, headers_superadmin
    ):
        supprime = db_user_factory()
        identifiants = _donnees_de(mongo_access, doc_tracker, supprime)

        _supprimer_utilisateur_via_api(client, headers_superadmin, supprime)

        ligne = mongo_access.consommation_collection.find_one({"_id": identifiants["consommation"]})
        assert ligne is not None
        assert ligne["user_email"] == f"supprime-{supprime['_id']}@anonyme.invalid"
        assert ligne["cout_micros"] == 1234
        assert mongo_access.consommation_collection.count_documents({"user_email": supprime["email"]}) == 0

    def test_le_nom_du_formateur_supprime_est_neutralise_dans_ses_sessions(
        self, client, mongo_access, doc_tracker, db_user_factory, headers_superadmin
    ):
        supprime = db_user_factory(roles=["Formateur"])
        identifiants = _donnees_de(mongo_access, doc_tracker, supprime)

        _supprimer_utilisateur_via_api(client, headers_superadmin, supprime)

        session = mongo_access.sessions_collection.find_one({"_id": identifiants["session"]})
        assert session is not None
        assert session["formateur_name"] == "Formateur supprimé"

    def test_l_utilisateur_supprime_est_retire_des_membres_de_ses_groupes(
        self, client, mongo_access, db_user_factory, db_group_factory, headers_superadmin, org_id_str
    ):
        supprime = db_user_factory()
        conserve = db_user_factory()
        groupe = db_group_factory(
            organism_id=org_id_str, membres=[str(supprime["_id"]), str(conserve["_id"])]
        )

        _supprimer_utilisateur_via_api(client, headers_superadmin, supprime)

        groupe_apres = mongo_access.groupe_collection.find_one({"_id": groupe["_id"]})
        assert groupe_apres["membres"] == [str(conserve["_id"])]

    def test_les_donnees_des_autres_utilisateurs_ne_sont_pas_touchees(
        self, client, mongo_access, doc_tracker, db_user_factory, headers_superadmin
    ):
        supprime = db_user_factory()
        temoin = db_user_factory(roles=["Formateur"])
        _donnees_de(mongo_access, doc_tracker, supprime)
        identifiants_temoin = _donnees_de(mongo_access, doc_tracker, temoin)

        _supprimer_utilisateur_via_api(client, headers_superadmin, supprime)

        for nom_collection, _ in COLLECTIONS_EFFACEES:
            restes = getattr(mongo_access, nom_collection).count_documents({"user_email": temoin["email"]})
            assert restes == 1, f"Les données du témoin ont été touchées dans {nom_collection}"
        ligne = mongo_access.consommation_collection.find_one({"_id": identifiants_temoin["consommation"]})
        assert ligne["user_email"] == temoin["email"]
        session = mongo_access.sessions_collection.find_one({"_id": identifiants_temoin["session"]})
        assert session["formateur_name"] == f"Nom de {temoin['email']}"
        assert mongo_access.utilisateurs_collection.find_one({"_id": temoin["_id"]}) is not None
