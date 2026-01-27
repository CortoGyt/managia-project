from typing import List
from datetime import datetime
from pymongo.results import DeleteResult
import bson

from app.models.prompt_model import PromptUpdate
from app.connector.connectorBDD import MongoAccess


class PromptCRUD:
    """
    Classe pour gérer les opérations CRUD (Create, Read, Update, Delete)
    sur les prompts stockés dans MongoDB pour EdenAI uniquement.
    """

    def __init__(self):
        """
        Initialise une instance de PromptCRUD et la connexion à la collection Mongo.
        """
        self.db = MongoAccess().prompt_collection

    def create_prompt_from_external(
        self,
        prompt_data: dict,
        generated_response: str,
        user_email: str,
        page: str,
        modelused: str,
        cost: float = 0.0,
        tokens_in: int = 0,
        tokens_out: int = 0,
        total_tokens: int = 0
    ) -> dict:
        """
        Crée un prompt en base de données à partir d'une réponse externe (ici EdenAI).

        Args:
            prompt_data (dict): Contient 'user_prompt', éventuellement 'image' et 'image_name'.
            generated_response (str): Texte ou URL généré par EdenAI.
            user_email (str): Email de l'utilisateur.
            page (str): Page associée au prompt.
            modelused (str): Nom ou ID du modèle utilisé.
            cost (float, optional): Coût de la génération.

        Returns:
            dict: Détails du prompt créé.
        """
        document = {
            "user_email": user_email,
            "user_prompt": prompt_data["user_prompt"],
            "generated_response": generated_response,
            "modelused": modelused,
            "page": page,
            "image": prompt_data.get("image"),
            "image_name": prompt_data.get("image_name"),
            "cost": cost,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "total_tokens": total_tokens,
            "created_at": datetime.now().isoformat()
        }

        result = self.db.insert_one(document)
        prompt_id = result.inserted_id

        return {
            "prompt_id": str(prompt_id),
            "message": "Prompt created successfully",
            "user_prompt": document["user_prompt"],
            "generated_response": document["generated_response"],
            "user_email": user_email,
            "modelused": modelused,
            "page": page,
            "image": document["image"],
            "image_name": document["image_name"],
            "created_at": document["created_at"],
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "total_tokens": total_tokens,
            "cost": cost
        }

    def get_prompts_by_user(self, user_email: str) -> List[dict]:
        """Récupère tous les prompts d'un utilisateur."""
        return list(self.db.find({"user_email": user_email}))

    def get_prompts_by_user_model_page(self, user_email: str, model: str, page: str) -> List[dict]:
        """Récupère les prompts d'un utilisateur pour un modèle et une page spécifique."""
        return list(self.db.find({"user_email": user_email, "modelused": model, "page": page}))

    def get_prompts_by_user_model(self, user_email: str, model: str) -> List[dict]:
        """Récupère les prompts d'un utilisateur pour un modèle spécifique."""
        return list(self.db.find({"user_email": user_email, "modelused": model}))

    def get_prompt(self, prompt_id: str) -> dict:
        """Récupère un prompt par son ID."""
        return self.db.find_one({"_id": bson.ObjectId(prompt_id)})

    def update_prompt_by_id(self, prompt_id: str, update_data: PromptUpdate) -> dict:
        """
        Met à jour un prompt existant.

        Args:
            prompt_id (str): ID du prompt.
            update_data (PromptUpdate): Champs à mettre à jour.

        Returns:
            dict: Prompt mis à jour.
        """
        updated_data = {k: v for k, v in update_data.dict().items() if v is not None}
        if updated_data:
            self.db.update_one({"_id": bson.ObjectId(prompt_id)}, {"$set": updated_data})
        return self.get_prompt(prompt_id)

    def delete_prompt_by_id(self, prompt_id: str) -> DeleteResult:
        """Supprime un prompt par son ID."""
        return self.db.delete_one({"_id": bson.ObjectId(prompt_id)})
