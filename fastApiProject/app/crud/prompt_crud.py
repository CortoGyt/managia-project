import bson
from app.core.logger import get_logger
from app.crud.base_crud import BaseCRUD
from app.models.prompt_model import PromptUpdate
from bson.errors import InvalidId

logger = get_logger(__name__)

MODEL_ID_MAPPING = {
    "mistral-small": ["mistral-small", "small"],
}


class PromptCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.prompt_collection

    def get_prompts_by_user_model_page(self, email: str, model_id: str, page: str):
        model_variants = MODEL_ID_MAPPING.get(model_id, [model_id])
        cursor = self.db.find({
            "user_email": email,
            "modelused": {"$in": model_variants},
            "page": page,
            "type": {"$ne": "comparison"},
        }).sort("created_at", -1)
        return self._serialize_list(list(cursor))

    def get_prompts_by_user(self, user_email: str):
        cursor = self.db.find({"user_email": user_email, "type": {"$ne": "comparison"}}).sort("created_at", -1)
        return self._serialize_list(list(cursor))

    def get_prompt_by_id(self, prompt_id: str):
        try:
            prompt = self.db.find_one({"_id": bson.ObjectId(prompt_id)})
        except (InvalidId, ValueError, TypeError):
            # Repli : essaie avec l'ID sous forme de chaîne
            prompt = self.db.find_one({"_id": prompt_id})
        return self._serialize(prompt)

    def update_prompt_by_id(self, prompt_id: str, update_data: PromptUpdate):
        data = {}
        for k, v in update_data.model_dump().items():
            if v is not None:
                data[k] = v
        if data:
            try:
                self.db.update_one({"_id": bson.ObjectId(prompt_id)}, {"$set": data})
            except (InvalidId, ValueError, TypeError):
                # Repli : essaie avec l'ID sous forme de chaîne
                self.db.update_one({"_id": prompt_id}, {"$set": data})
        return self.get_prompt_by_id(prompt_id)

    def delete_prompt_by_id(self, prompt_id: str):
        try:
            return self.db.delete_one({"_id": bson.ObjectId(prompt_id)})
        except (InvalidId, ValueError, TypeError):
            # Repli : essaie avec l'ID sous forme de chaîne
            return self.db.delete_one({"_id": prompt_id})

    def get_comparisons_by_page(self, user_email: str, page: str):
        cursor = self.db.find({"type": "comparison", "page": page, "user_email": user_email}).sort("created_at", -1)
        return self._serialize_list(list(cursor))

    def get_comparisons_by_user(self, user_email: str):
        cursor = self.db.find({"user_email": user_email, "type": "comparison"}).sort("created_at", -1)
        return self._serialize_list(list(cursor))

    def get_comparison_by_id(self, comparison_id: str):
        comparison = self.db.find_one({"comparison_id": comparison_id})
        return self._serialize(comparison)
