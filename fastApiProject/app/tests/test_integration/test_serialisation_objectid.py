"""
Sérialisation des ObjectId : la couche CRUD des utilisateurs renvoie un _id en chaîne.

Les groupes, sessions et organismes sont vérifiés au niveau des routes dans
test_integration/test_contrats_des_endpoints.py.
"""


import pytest
from app.crud.users_crud import UserCRUD
from bson import ObjectId


class TestAllerRetourDesObjectId:
    """
    Teste que les champs ObjectId sont sérialisés en chaînes dans les réponses de l'API.

    Critères de réussite :
    - le champ _id est une chaîne, pas {"$oid": "..."}
    - toutes les références ObjectId (organism_id, session_id, etc.) sont des chaînes
    - les tableaux (admin_ids, membres) contiennent des chaînes, pas des ObjectId
    """

    @pytest.mark.asyncio
    async def test_l_id_d_un_utilisateur_est_une_chaine_dans_la_reponse_crud(self, client, fabrique_utilisateur_en_base):
        """Crée un utilisateur via le service, vérifie que _id est une chaîne dans la réponse CRUD."""
        # Création de l'utilisateur via la factory
        user_data = fabrique_utilisateur_en_base()

        # Récupération via UserCRUD (simule la couche service)
        user_crud = UserCRUD()
        user = user_crud.obtenir_utilisateur_par_email(email=user_data["email"])

        # Vérifie que _id est une chaîne
        assert isinstance(user["_id"], str), f"User._id devrait être une chaîne, obtenu {type(user['_id'])}"
        assert not isinstance(user["_id"], ObjectId), "User._id ne devrait pas être une instance d'ObjectId"
