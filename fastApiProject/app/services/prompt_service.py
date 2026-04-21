from typing import Any, Dict, Optional, List
from fastapi import UploadFile
from app.crud.prompt_crud import PromptCRUD
from app.connector.eden_client import EdenAIClient
from app.core.logger import get_logger

logger = get_logger(__name__)

class PromptService:
    def __init__(self, eden_client: EdenAIClient):
        self.crud = PromptCRUD(eden_client)
        self.eden_client = eden_client

    async def create_prompt(self, model_instance, user_prompt: str, user_email: str, page: str, file: Optional[UploadFile] = None) -> Dict[str, Any]:
        # Keep 'await' here ONLY if the CRUD create_prompt is async
        return await self.crud.create_prompt(
            model_instance=model_instance,
            user_prompt=user_prompt,
            user_email=user_email,
            page=page,
            file=file
        )

    async def get_prompt_by_id(self, id: str) -> Optional[Dict[str, Any]]:
        # REMOVED await because CRUD returns a dict directly
        return self.crud.get_prompt_by_id(id)

    async def update_prompt_by_id(self, id: str, update_data: Any) -> Optional[Dict[str, Any]]:
        # REMOVED await
        return self.crud.update_prompt_by_id(id, update_data)

    async def delete_prompt_by_id(self, id: str):
        # REMOVED await because CRUD returns a DeleteResult directly
        return self.crud.delete_prompt_by_id(id)

    async def list_prompts_user(self, user_email: str) -> List[Dict[str, Any]]:
        # REMOVED await
        prompts = self.crud.get_prompts_by_user(user_email)
        return self._sort_prompts(prompts)

    async def list_prompts_by_user_model_page(self, email: str, model_id: str, page: str) -> List[Dict[str, Any]]:
        # REMOVED await
        prompts = self.crud.get_prompts_by_user_model_page(email, model_id, page)
        return self._sort_prompts(prompts)

    def _sort_prompts(self, prompts: List[Dict]) -> List[Dict]:
        if not prompts:
            return []
        prompts.sort(
            key=lambda x: x.get("created_at", {}).get("$date", "") 
            if isinstance(x.get("created_at"), dict) 
            else str(x.get("created_at", "")),
            reverse=True
        )
        return prompts