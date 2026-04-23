import bson
import base64
import tiktoken
import asyncio
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from fastapi import UploadFile

from app.connector.eden_client import EdenAIClient
from app.connector.connectorBDD import MongoAccess
from app.models.prompt_model import PromptUpdate
from app.core.logger import get_logger

logger = get_logger(__name__)

# Mapping for backward compatibility
MODEL_ID_MAPPING = {
    "mistral-small": ["mistral-small", "small"],
}

class PromptCRUD:
    def __init__(self, eden_client: EdenAIClient):
        self.db = MongoAccess().prompt_collection
        self.eden_client = eden_client
        self._encoding = tiktoken.get_encoding("cl100k_base")

    def _count_tokens(self, text: str) -> int:
        """Calcul simple des tokens."""
        try:
            return len(self._encoding.encode(text))
        except Exception as e:
            logger.warning(f"tiktoken failed, falling back to word count: {e}")
            return len(text.split())

    async def _process_file(self, file: Optional[UploadFile]) -> Dict[str, Any]:
        """Encode le fichier en base64 pour les modèles Vision."""
        if file:
            content = await file.read()
            return {
                "image_base64": base64.b64encode(content).decode("utf-8"),
                "image_name": file.filename
            }
        return {"image_base64": None, "image_name": None}

    async def create_prompt(
        self,
        model_instance,
        user_prompt: str,
        user_email: str,
        page: str,
        file: Optional[UploadFile] = None
    ) -> Dict[str, Any]:
        """Cycle complet : Fichier -> EdenAI -> Tokens -> MongoDB."""
        file_data = await self._process_file(file)
        tokens_in = self._count_tokens(user_prompt)

        eden_res = await self.eden_client.call_factory_model(model_instance, user_prompt)
        generated_response = eden_res.get("generated_response", "")
        tokens_out = self._count_tokens(generated_response)

        document = {
            "user_email": user_email,
            "user_prompt": user_prompt,
            "generated_response": generated_response,
            "modelused": model_instance.model,
            "page": page,
            "image_name": file_data["image_name"],
            "cost": eden_res.get("cost", 0.0),
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "total_tokens": tokens_in + tokens_out,
            "type": "text",
            "created_at": datetime.now(timezone.utc)
        }

        result = self.db.insert_one(document)
        document["_id"] = str(result.inserted_id)
        return document

    async def create_comparison(
        self,
        model_instance_1,
        model_instance_2,
        user_prompt: str,
        user_email: str,
        page: str,
        file: Optional[UploadFile] = None
    ) -> Dict[str, Any]:
        """Parallel call to models and storage."""
        file_data = await self._process_file(file)
        tokens_in = self._count_tokens(user_prompt)
        comparison_id = str(uuid.uuid4())
        
        eden_res_1, eden_res_2 = await asyncio.gather(
            self.eden_client.call_factory_model(model_instance_1, user_prompt),
            self.eden_client.call_factory_model(model_instance_2, user_prompt)
        )
        
        responses = [
            {
                "model_id": model_instance_1.model,
                "generated_response": eden_res_1.get("generated_response", ""),
                "cost": eden_res_1.get("cost", 0.0),
                "tokens_out": self._count_tokens(eden_res_1.get("generated_response", ""))
            },
            {
                "model_id": model_instance_2.model,
                "generated_response": eden_res_2.get("generated_response", ""),
                "cost": eden_res_2.get("cost", 0.0),
                "tokens_out": self._count_tokens(eden_res_2.get("generated_response", ""))
            }
        ]
        
        document = {
            "comparison_id": comparison_id,
            "user_email": user_email,
            "user_prompt": user_prompt,
            "responses": responses,
            "page": page,
            "image_name": file_data["image_name"],
            "tokens_in": tokens_in,
            "total_cost": responses[0]["cost"] + responses[1]["cost"],
            "type": "comparison",
            "created_at": datetime.now(timezone.utc)
        }
        
        result = self.db.insert_one(document)
        document["_id"] = str(result.inserted_id)
        return document

    def get_prompts_by_user_model_page(self, email: str, model_id: str, page: str):
        model_variants = MODEL_ID_MAPPING.get(model_id, [model_id])
        cursor = self.db.find({
            "user_email": email,
            "modelused": {"$in": model_variants},
            "page": page,
            "type": {"$ne": "comparison"}
        }).sort("created_at", -1)
        return [{**p, "_id": str(p["_id"])} for p in cursor]

    def get_prompts_by_user(self, user_email: str):
        cursor = self.db.find({"user_email": user_email, "type": {"$ne": "comparison"}}).sort("created_at", -1)
        return [{**p, "_id": str(p["_id"])} for p in cursor]

    def get_prompt_by_id(self, prompt_id: str):
        prompt = None
        try:
            prompt = self.db.find_one({"_id": bson.ObjectId(prompt_id)})
        except Exception:
            prompt = self.db.find_one({"_id": prompt_id})
        if prompt:
            prompt["_id"] = str(prompt["_id"])
        return prompt

    def update_prompt_by_id(self, prompt_id: str, update_data: PromptUpdate):
        data = {k: v for k, v in update_data.model_dump().items() if v is not None}
        if data:
            try:
                self.db.update_one({"_id": bson.ObjectId(prompt_id)}, {"$set": data})
            except Exception:
                self.db.update_one({"_id": prompt_id}, {"$set": data})
        return self.get_prompt_by_id(prompt_id)

    def delete_prompt_by_id(self, prompt_id: str):
        try:
            return self.db.delete_one({"_id": bson.ObjectId(prompt_id)})
        except Exception:
            return self.db.delete_one({"_id": prompt_id})

    def get_comparisons_by_page(self, page: str):
        cursor = self.db.find({"type": "comparison", "page": page}).sort("created_at", -1)
        return [{**c, "_id": str(c["_id"])} for c in cursor]

    def get_comparisons_by_user(self, user_email: str):
        cursor = self.db.find({"user_email": user_email, "type": "comparison"}).sort("created_at", -1)
        return [{**c, "_id": str(c["_id"])} for c in cursor]

    def get_comparison_by_id(self, comparison_id: str):
        comparison = self.db.find_one({"comparison_id": comparison_id})
        if comparison:
            comparison["_id"] = str(comparison["_id"])
        return comparison