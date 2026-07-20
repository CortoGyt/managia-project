from typing import List, Optional

from app.models.session_template_model import SessionTemplateBase, SessionTemplateUpdate
from app.crud.base_crud import BaseCRUD


class SessionTemplateCRUD(BaseCRUD):
    """CRUD for SessionTemplate - follows SessionCRUD pattern"""

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.session_templates_collection

    def create_template(self, template_data: SessionTemplateBase) -> dict:
        """Insert new template with timestamps"""
        from datetime import datetime
        doc = template_data.model_dump(by_alias=False)
        doc["created_at"] = datetime.utcnow()
        doc["updated_at"] = datetime.utcnow()
        return self._insert(doc)

    def get_all_templates(self, query: dict = None) -> List[dict]:
        """List all templates matching query, sorted by creation date (newest first)"""
        return self._list(query or {}, sort_field="created_at", sort_dir=-1)

    def get_template(self, template_id: str) -> Optional[dict]:
        """Get single template by ID"""
        return self._get_by_id(template_id)

    def update_template(self, template_id: str, template_data: SessionTemplateUpdate) -> Optional[dict]:
        """Update template with only non-None fields"""
        from datetime import datetime
        fields = {}
        for key, value in template_data.model_dump().items():
            if value is not None:
                fields[key] = value
        # Always update the updated_at timestamp
        fields["updated_at"] = datetime.utcnow()
        return self._update(template_id, fields)

    def delete_template(self, template_id: str) -> bool:
        """Delete template by ID"""
        return self._delete(template_id)
