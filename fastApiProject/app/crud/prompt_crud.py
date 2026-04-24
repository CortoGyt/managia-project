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
    def __init__(self):
        self.db = MongoAccess().prompt_collection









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