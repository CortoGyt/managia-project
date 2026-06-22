from typing import List

from fastapi import HTTPException
from bson.errors import InvalidId
from fastApiProject.app.crud.base_crud import BaseCRUD
from fastApiProject.app.models.comments_model import CommentModel, CommentModelDisplay


class CommentaireCRUD(BaseCRUD):

    def __init__(self):
        """
        Initialise une nouvelle instance de la classe avec une connexion à la collection 'commentaire' de la base de données MongoDB.
        """
        super().__init__()
        self.db = self.mongo_access.commentaire_collection

    def get_all_comments(self) -> List[CommentModel]:
        """
        Récupère tous les commentaires de la base de données.

        Returns:
            List[CommentModel]: Une liste de modèles de commentaires.
        """
        comments = self.db.find()

        return [CommentModel(**comment) for comment in comments]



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
