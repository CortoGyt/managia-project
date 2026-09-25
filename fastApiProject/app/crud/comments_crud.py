
from app.crud.base_crud import BaseCRUD
from app.models.comments_model import CommentModel, CommentModelDisplay
from bson.errors import InvalidId
from fastapi import HTTPException


class CommentaireCRUD(BaseCRUD):

    def __init__(self):
        """
        Initialise une nouvelle instance de la classe avec une connexion à la collection 'commentaire' de la base de données MongoDB.
        """
        super().__init__()
        self.db = self.mongo_access.commentaire_collection

    def get_all_comments(self, current_user=None) -> list[CommentModel]:
        """
        Récupère tous les commentaires de la base de données, filtrés selon le rôle de l'utilisateur.

        Filtrage selon le rôle :
        - SuperAdmin : tous les commentaires (aucun filtre)
        - Admin/Formateur : commentaires de leur organisme (correspondance sur organism_id)
        - Formé : uniquement ses propres commentaires (correspondance sur user_email)

        Args:
            current_user: Objet utilisateur actuellement authentifié

        Returns:
            List[CommentModel]: Liste des commentaires filtrés selon le rôle et l'organisme
        """
        if not current_user:
            return []

        # Détermine le filtre selon le rôle de l'utilisateur
        if "SuperAdmin" in current_user.roles:
            # Le SuperAdmin voit tous les commentaires
            filter_query = {}
        elif "Admin" in current_user.roles or "Formateur" in current_user.roles:
            # Admin et Formateur ne voient que les commentaires de leur organisme
            filter_query = {"organism_id": current_user.organism_id}
        elif "Formé" in current_user.roles:
            # Formé ne voit que ses propres commentaires
            filter_query = {"user_email": current_user.email}
        else:
            # Rôle inconnu, aucun accès
            return []

        comments = self.db.find(filter_query)
        result = []
        for comment in comments:
            result.append(CommentModel(**comment))
        return result



    def get_comment_by_id(self, id: str) -> CommentModel:
        """
        Récupère un commentaire par son identifiant MongoDB (_id).
        """
        from bson import ObjectId
        try:
            obj_id = ObjectId(id)
        except (InvalidId, ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Format d'ID de commentaire invalide")
        comment = self.db.find_one({"_id": obj_id})
        if comment is None:
            raise HTTPException(status_code=404, detail="Commentaire introuvable")
        return CommentModel(**comment)

    def add_comment(self, comment: CommentModelDisplay):
        doc = comment.model_dump()
        return self._insert(doc)

    def delete_comment(self, id: str) -> CommentModel:
        """
        Supprime un commentaire en fonction de son identifiant MongoDB (_id).
        """
        from bson import ObjectId
        comment = self.get_comment_by_id(id)
        obj_id = ObjectId(id)
        self.db.delete_one({"_id": obj_id})
        return comment
