from typing import List

from fastapi import HTTPException
from bson.errors import InvalidId
from app.crud.base_crud import BaseCRUD
from app.models.comments_model import CommentModel, CommentModelDisplay


class CommentaireCRUD(BaseCRUD):

    def __init__(self):
        """
        Initialise une nouvelle instance de la classe avec une connexion à la collection 'commentaire' de la base de données MongoDB.
        """
        super().__init__()
        self.db = self.mongo_access.commentaire_collection

    def get_all_comments(self, current_user=None) -> List[CommentModel]:
        """
        Récupère tous les commentaires de la base de données, scoped by user role.

        Role-based scoping:
        - SuperAdmin: All comments (no filter)
        - Admin/Formateur: Comments from their organization (organism_id match)
        - Formé: Only their own comments (user_email match)

        Args:
            current_user: Current authenticated user object

        Returns:
            List[CommentModel]: Filtered list of comments based on user role and organization
        """
        if not current_user:
            return []

        # Determine filter based on user role
        if "SuperAdmin" in current_user.roles:
            # SuperAdmin sees all comments
            filter_query = {}
        elif "Admin" in current_user.roles or "Formateur" in current_user.roles:
            # Admin and Formateur see comments from their organization only
            filter_query = {"organism_id": current_user.organism_id}
        elif "Formé" in current_user.roles:
            # Formé sees only their own comments
            filter_query = {"user_email": current_user.email}
        else:
            # Unknown role, no access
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
        except (InvalidId, ValueError, TypeError) as e:
            raise HTTPException(status_code=400, detail="Invalid comment id format")
        comment = self.db.find_one({"_id": obj_id})
        if comment is None:
            raise HTTPException(status_code=404, detail="Comment not found")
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
