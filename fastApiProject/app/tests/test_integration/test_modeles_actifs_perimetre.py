"""
Test d'intégration : scoping par organisme de /models/active et /models/active/{type}.

AVANT CE FIX : ces deux routes exigeaient
seulement une authentification (obtenir_utilisateur_courant) et renvoyaient TOUS les modèles
actifs de la plateforme, tous organismes confondus, à n'importe quel rôle. Un Formé ou
un Formateur pouvait ainsi lire le catalogue complet de modèles (y compris ceux non
alloués à son organisme), hors du périmètre que /sessions/available-models leur impose
normalement.

Correctif : pour un rôle autre que SuperAdmin/Admin, les deux routes filtrent
maintenant le résultat sur les model_id listés dans les préférences de l'organisme de
l'appelant (app.crud.preferences_crud.obtenir_modeles_autorises_organisme_sync), au lieu de
renvoyer le catalogue complet ou de refuser l'accès (refuser aurait cassé
reactapp/src/hooks/fetchModelHistory.tsx, appelé par tous les rôles). Admin/SuperAdmin
continuent de voir le catalogue complet (nécessaire pour l'allocation de modèles aux
organismes/sessions).
"""

from datetime import timedelta

from app.auth.oauth2 import creer_token_acces
from app.crud.preferences_crud import preferences_crud

# model_id seedés par la fixture de session preparer_modeles_de_test (conftest.py)
MODELE_TEXTE_AUTORISE = "gpt-4o-mini"
MODELE_TEXTE_NON_AUTORISE = "mistral-small"
MODELE_IMAGE_NON_AUTORISE = "dall-e-3"


def _en_tetes(email: str) -> dict:
    token = creer_token_acces(data={"sub": email}, expires_delta=timedelta(days=1))
    return {"Authorization": f"Bearer {token}"}


class TestPerimetreDesModelesActifs:
    def test_formateur_ne_voit_que_les_modeles_autorises_pour_son_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory
    ):
        org = db_organisme_factory(org_code="MODELSCOPE1")
        preferences_crud.creer_ou_mettre_a_jour_preference(org["_id"], [MODELE_TEXTE_AUTORISE])
        try:
            formateur = fabrique_utilisateur_en_base(roles=["Formateur"], organism_id=org["_id"])
            headers = _en_tetes(formateur["email"])

            response = client.get("/models/active", headers=headers)
            assert response.status_code == 200, response.text
            model_ids = {m["model_id"] for m in response.json()}
            assert model_ids == {MODELE_TEXTE_AUTORISE}, (
                "le Formateur ne doit voir que les modèles autorisés pour son organisme"
            )

            response_type = client.get("/models/active/text", headers=headers)
            assert response_type.status_code == 200, response_type.text
            model_ids_type = {m["model_id"] for m in response_type.json()}
            assert model_ids_type == {MODELE_TEXTE_AUTORISE}

            response_image = client.get("/models/active/image", headers=headers)
            assert response_image.status_code == 200, response_image.text
            assert response_image.json() == [], (
                "aucun modèle image n'est autorisé pour cet organisme"
            )
        finally:
            preferences_crud.supprimer_preference(org["_id"])

    def test_superadmin_voit_le_catalogue_complet_malgre_la_restriction_de_son_organisme(
        self, client, fabrique_utilisateur_en_base, db_organisme_factory
    ):
        org = db_organisme_factory(org_code="MODELSCOPE2")
        preferences_crud.creer_ou_mettre_a_jour_preference(org["_id"], [MODELE_TEXTE_AUTORISE])
        try:
            superadmin = fabrique_utilisateur_en_base(roles=["SuperAdmin"], organism_id=org["_id"])
            headers = _en_tetes(superadmin["email"])

            response = client.get("/models/active", headers=headers)
            assert response.status_code == 200, response.text
            model_ids = {m["model_id"] for m in response.json()}
            assert MODELE_TEXTE_NON_AUTORISE in model_ids, (
                "un SuperAdmin doit voir le catalogue complet, pas seulement les modèles "
                "autorisés pour son propre organisme"
            )
            assert MODELE_IMAGE_NON_AUTORISE in model_ids
        finally:
            preferences_crud.supprimer_preference(org["_id"])
