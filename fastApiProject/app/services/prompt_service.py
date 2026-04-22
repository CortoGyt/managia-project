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

    # --- Prompt Methods ---

    async def create_prompt(self, model_instance, user_prompt: str, user_email: str, page: str, file: Optional[UploadFile] = None) -> Dict[str, Any]:
        return await self.crud.create_prompt(
            model_instance=model_instance,
            user_prompt=user_prompt,
            user_email=user_email,
            page=page,
            file=file
        )

    async def get_prompt_by_id(self, id: str) -> Optional[Dict[str, Any]]:
        return self.crud.get_prompt_by_id(id)

    async def list_prompts_user(self, user_email: str) -> List[Dict[str, Any]]:
        prompts = self.crud.get_prompts_by_user(user_email)
        return self._sort_items(prompts)

    # --- Comparison Methods (NEW) ---

    async def get_comparison_by_id(self, id: str) -> Optional[Dict[str, Any]]:
        """Fetch a specific comparison by ID."""
        # Ensure this method exists in your PromptCRUD
        return self.crud.get_comparison_by_id(id)

    async def list_comparisons_user(self, user_email: str) -> List[Dict[str, Any]]:
        """Fetch all comparisons for a specific user."""
        # Ensure this method exists in your PromptCRUD
        comparisons = self.crud.get_comparisons_by_user(user_email)
        return self._sort_items(comparisons)

    async def list_comparisons_by_page(self, page: str) -> List[Dict[str, Any]]:
        """Fetch all comparisons for a specific page."""
        # Ensure this method exists in your PromptCRUD
        comparisons = self.crud.get_comparisons_by_page(page)
        return self._sort_items(comparisons)

    # --- Helper Methods ---

    async def update_prompt_by_id(self, id: str, update_data: Any) -> Optional[Dict[str, Any]]:
        return self.crud.update_prompt_by_id(id, update_data)

    async def delete_prompt_by_id(self, id: str):
        return self.crud.delete_prompt_by_id(id)

    def _sort_items(self, items: List[Dict]) -> List[Dict]:
        """Generic sort helper for prompts and comparisons."""
        if not items:
            return []
        items.sort(
            key=lambda x: x.get("created_at", {}).get("$date", "") 
            if isinstance(x.get("created_at"), dict) 
            else str(x.get("created_at", "")),
            reverse=True
        )
        return items