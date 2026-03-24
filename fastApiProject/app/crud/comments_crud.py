from typing import List

from fastapi import HTTPException
from app.connector.connectorBDD import MongoAccess
from app.models.comments_model import CommentModel, CommentModelDisplay


class CommentaireCRUD:

    def __init__(self):
        """
        Initialise une nouvelle instance de la classe avec une connexion à la collection 'commentaire' de la base de données MongoDB.
        """
        self.db = MongoAccess().commentaire_collection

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
        Récupère un commentaire par son identifiant.

        Args:
            id (int): L'identifiant unique du commentaire.

        Returns:
            CommentModel: Le modèle de commentaire correspondant à l'identifiant fourni.
            
        Raises:
            HTTPException: Si le commentaire n'est pas trouvé.
        """
        comment = self.db.find_one({"id": id})
        if comment is None:
            raise HTTPException(status_code=404, detail="Comment not found")
        return CommentModel(**comment)

    def add_comment(self, comment: CommentModelDisplay):
        """
        Ajoute un commentaire à la base de données.

        Args:
            comment (CommentModelDisplay): Le modèle de commentaire à ajouter.

        Returns:
            dict: Le commentaire ajouté avec l'_id MongoDB.
        """
        result = self.db.insert_one(comment.model_dump())
        # Return the comment with the MongoDB _id for tracking
        inserted_comment = self.db.find_one({"_id": result.inserted_id})
        return inserted_comment

    def delete_comment(self, id: str) -> CommentModel:
        """
        Supprime un commentaire en fonction de son identifiant.

        Args:
            id (int): L'identifiant du commentaire à supprimer.

        Returns:
            CommentModel: Le modèle de commentaire supprimé.
        """
        comment = self.get_comment_by_id(id)
        self.db.delete_one({"id": id})
        return comment