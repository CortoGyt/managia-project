from typing import Any, Dict, Optional, List
from datetime import datetime, timezone
from fastapi import UploadFile, HTTPException
import base64
import asyncio
from pymongo.errors import PyMongoError

from app.services.base import ServiceBase
from app.crud.prompt_crud import PromptCRUD
from app.connector.eden_client import EdenAIClient
from app.core.logger import get_logger
from app.core.constants import MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB, MAX_PROMPT_TOKENS

logger = get_logger(__name__)

class PromptService(ServiceBase):
    """Prompt service for LLM interactions and comparisons.

    REFACTORED: Now extends ServiceBase for consistent MongoDB access.

    Direct DB access (create_prompt, create_comparison):
    - Uses self.crud.db.insert_one() because PromptCRUD doesn't have create methods
    - Simple document inserts don't require CRUD abstraction overhead
    - Documents are built programmatically, not from user models
    """
    def __init__(self, eden_client: EdenAIClient):
        super().__init__()
        self.crud = PromptCRUD()
        self.eden_client = eden_client
        import tiktoken
        self._encoding = tiktoken.get_encoding("cl100k_base")

    def _count_tokens(self, text: str) -> int:
        """Simple token count using tiktoken, fallback to word count."""
        try:
            return len(self._encoding.encode(text))
        except (AttributeError, TypeError, ImportError) as e:
            logger.warning(f"tiktoken failed: {type(e).__name__} - {e}. Falling back to word count.")
            return len(text.split())

    def _validate_prompt_length(self, user_prompt: str) -> int:
        """
        Reject prompts over MAX_PROMPT_TOKENS before any external API call.
        Returns tokens_in so callers don't have to count twice.
        """
        tokens_in = self._count_tokens(user_prompt)
        if tokens_in > MAX_PROMPT_TOKENS:
            raise HTTPException(
                status_code=413,
                detail=f"Prompt too long: {tokens_in} tokens (max {MAX_PROMPT_TOKENS})"
            )
        return tokens_in

    async def _process_file(self, file: Optional[UploadFile]) -> Dict[str, Any]:
        """Encode file as base64 for Vision models."""
        if file:
            content = await file.read()
            if len(content) > MAX_FILE_SIZE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=f"File size exceeds maximum allowed ({MAX_FILE_SIZE_MB}MB)"
                )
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
        """Full cycle: File -> EdenAI -> Tokens -> MongoDB."""
        tokens_in = self._validate_prompt_length(user_prompt)
        file_data = await self._process_file(file)

        logger.info(f"[PromptService.create_prompt] Model: {model_instance.model}, Page: {page}")
        eden_res = await self.eden_client.call_factory_model(model_instance, user_prompt)
        logger.info(f"📨 [EdenAI Response] {model_instance.model}: {eden_res}")

        generated_response = eden_res.get("generated_response", "")
        tokens_out = self._count_tokens(generated_response)

        logger.info(f"[OK] [Token Count] in={tokens_in}, out={tokens_out}, response_len={len(generated_response)}")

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

        try:
            result = self.crud.db.insert_one(document)
            document["_id"] = str(result.inserted_id)
            return document
        except PyMongoError as e:
            logger.error(f"MongoDB error storing prompt for {user_email}: {type(e).__name__} - {e}")
            raise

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
        tokens_in = self._validate_prompt_length(user_prompt)
        file_data = await self._process_file(file)
        import uuid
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

        try:
            result = self.crud.db.insert_one(document)
            document["_id"] = str(result.inserted_id)
            return document
        except PyMongoError as e:
            logger.error(f"MongoDB error storing comparison for {user_email}: {type(e).__name__} - {e}")
            raise

    async def list_prompts_by_model_and_page(self, email: str, model_id: str, page: str) -> List[Dict[str, Any]]:
        prompts = self.crud.get_prompts_by_user_model_page(email, model_id, page)
        return self._sort_items(prompts)

    def _check_prompt_access(self, resource: dict, current_user, action: str = "access") -> None:
        """
        Raise 403 if current_user cannot perform action on this prompt/comparison.
        SuperAdmin: bypass entirely.
        Admin: allowed only if the resource owner is in the same organization.
        Everyone else: owner only (resource["user_email"] == current_user.email).
        """
        if not current_user:
            raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

        owner_email = resource.get("user_email")
        if owner_email == current_user.email:
            return

        roles = current_user.roles or []
        if "SuperAdmin" in roles:
            return

        if "Admin" in roles:
            from app.crud.users_crud import UserCRUD
            owner = UserCRUD().get_user_by_email(owner_email)
            owner_org = owner.get("organism_id") if owner else None
            if owner_org and str(owner_org) == str(current_user.organism_id):
                return
            raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

        raise HTTPException(status_code=403, detail=f"Not authorized to {action} this resource")

    async def get_prompt_by_id(self, id: str, current_user) -> Optional[Dict[str, Any]]:
        prompt = self.crud.get_prompt_by_id(id)
        if not prompt:
            return None
        self._check_prompt_access(prompt, current_user, "access")
        return prompt

    async def list_prompts_user(self, user_email: str) -> List[Dict[str, Any]]:
        prompts = self.crud.get_prompts_by_user(user_email)
        return self._sort_items(prompts)

    async def update_prompt_by_id(self, id: str, update_data: Any, current_user) -> Optional[Dict[str, Any]]:
        prompt = self.crud.get_prompt_by_id(id)
        if not prompt:
            return None
        self._check_prompt_access(prompt, current_user, "update")
        return self.crud.update_prompt_by_id(id, update_data)

    async def delete_prompt_by_id(self, id: str, current_user):
        prompt = self.crud.get_prompt_by_id(id)
        if not prompt:
            return None
        self._check_prompt_access(prompt, current_user, "delete")
        return self.crud.delete_prompt_by_id(id)

    async def list_comparisons_user(self, user_email: str) -> List[Dict[str, Any]]:
        comparisons = self.crud.get_comparisons_by_user(user_email)
        return self._sort_items(comparisons)

    async def list_comparisons_by_page(self, page: str) -> List[Dict[str, Any]]:
        comparisons = self.crud.get_comparisons_by_page(page)
        return self._sort_items(comparisons)

    async def get_comparison_by_id(self, id: str, current_user) -> Optional[Dict[str, Any]]:
        comparison = self.crud.get_comparison_by_id(id)
        if not comparison:
            return None
        self._check_prompt_access(comparison, current_user, "access")
        return comparison

    def _sort_items(self, items: List[Dict]) -> List[Dict]:
        if not items:
            return []
        try:
            items.sort(
                key=lambda x: x.get("created_at", {}).get("$date", "")
                if isinstance(x.get("created_at"), dict)
                else str(x.get("created_at", "")),
                reverse=True
            )
        except (KeyError, TypeError, AttributeError) as e:
            logger.error(f"Sorting error: {e}")
        return items
