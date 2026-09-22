from datetime import datetime, timezone

from app.crud.base_crud import BaseCRUD
from app.models.session_template_model import SessionTemplateBase, SessionTemplateUpdate


class SessionTemplateCRUD(BaseCRUD):
    """CRUD pour SessionTemplate - reprend le schéma de SessionCRUD"""

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.session_templates_collection

    def create_template(self, template_data: SessionTemplateBase) -> dict:
        """Insère un nouveau template avec ses horodatages"""
        doc = template_data.model_dump(by_alias=False)
        doc["created_at"] = datetime.now(timezone.utc)
        doc["updated_at"] = datetime.now(timezone.utc)
        return self._insert(doc)

    def get_all_templates(self, query: dict | None = None) -> list[dict]:
        """Liste tous les templates correspondant à la requête, triés par date de création (plus récents en premier)"""
        return self._list(query or {}, sort_field="created_at", sort_dir=-1)

    def get_template(self, template_id: str) -> dict | None:
        """Récupère un template par son ID"""
        return self._get_by_id(template_id)

    def update_template(self, template_id: str, template_data: SessionTemplateUpdate) -> dict | None:
        """Met à jour le template avec uniquement les champs non nuls"""
        fields = {}
        for key, value in template_data.model_dump().items():
            if value is not None:
                fields[key] = value
        # Met toujours à jour l'horodatage updated_at
        fields["updated_at"] = datetime.now(timezone.utc)
        return self._update(template_id, fields)

    def delete_template(self, template_id: str) -> bool:
        """Supprime un template par son ID"""
        return self._delete(template_id)
