from datetime import datetime, timezone

from app.crud.base_crud import BaseCRUD
from app.models.session_template_model import SessionTemplateBase, SessionTemplateUpdate


class SessionTemplateCRUD(BaseCRUD):
    """CRUD pour SessionTemplate"""

    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.session_templates_collection

    def creer_template(self, template_data: SessionTemplateBase) -> dict:
        """Insère un nouveau template avec ses horodatages"""
        doc = template_data.model_dump(by_alias=False)
        doc["created_at"] = datetime.now(timezone.utc)
        doc["updated_at"] = datetime.now(timezone.utc)
        return self._inserer(doc)

    def obtenir_tous_les_templates(self, query: dict | None = None) -> list[dict]:
        """Liste tous les templates correspondant à la requête, triés par date de création (plus récents en premier)"""
        return self._lister(query or {}, sort_field="created_at", sort_dir=-1)

    def obtenir_template(self, template_id: str) -> dict | None:
        """Récupère un template par son ID"""
        return self._obtenir_par_id(template_id)

    def mettre_a_jour_template(self, template_id: str, template_data: SessionTemplateUpdate) -> dict | None:
        """Met à jour le template avec uniquement les champs non nuls"""
        fields = {}
        for key, value in template_data.model_dump().items():
            if value is not None:
                fields[key] = value
        # Met toujours à jour l'horodatage updated_at
        fields["updated_at"] = datetime.now(timezone.utc)
        return self._mettre_a_jour(template_id, fields)

    def supprimer_template(self, template_id: str) -> bool:
        """Supprime un template par son ID"""
        return self._supprimer(template_id)
