from datetime import datetime, timezone

from app.crud.base_crud import BaseCRUD


class ModelCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.get_db_access()
        self.collection = self.mongo_access.models_config_collection

    def create_model_config(self, config_data: dict):
        config_data["created_at"] = datetime.now(timezone.utc).isoformat()
        result = self.collection.insert_one(config_data)
        return str(result.inserted_id)

    def list_models(self):
        # Récupère tous les modèles actifs
        return list(self.collection.find({"is_active": True}))

    def list_all_models(self):
        """Récupère TOUS les modèles (actifs et inactifs)"""
        return list(self.collection.find({}))

    def get_model_config(self, provider: str, model_type: str = "text"):
            return self.collection.find_one({
                "provider": provider,
                "type": model_type,
                "is_active": True
            })

    def get_active_models_by_type(self, model_type: str):
        """Récupère les modèles actifs pour un type spécifique (ex: 'text')"""
        return list(self.collection.find({
            "type": model_type,
            "is_active": True
        }))

    def get_model_by_id(self, model_id: str):
        """Récupère un modèle par son model_id"""
        return self.collection.find_one({"model_id": model_id})

    def update_model_active_state(
        self,
        model_id: str,
        is_active: bool,
        disabled_reason: str | None = None,
        disabled_by: str | None = None,
        disabled_at: datetime | None = None
    ):
        """
        Met à jour l'état is_active d'un modèle.

        Args:
            model_id: ID du modèle à mettre à jour
            is_active: Nouvel état actif
            disabled_reason: Motif de la désactivation (si is_active=False)
            disabled_by: Email de l'utilisateur qui a désactivé (si is_active=False)
            disabled_at: Horodatage de la désactivation (si is_active=False)

        Returns:
            bool: True si la mise à jour a réussi
        """
        update_dict = {
            "is_active": is_active,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }

        # Ajoute les métadonnées de désactivation si on désactive
        if not is_active:
            if disabled_reason:
                update_dict["disabled_reason"] = disabled_reason
            if disabled_by:
                update_dict["disabled_by"] = disabled_by
            if disabled_at:
                update_dict["disabled_at"] = disabled_at.isoformat()
        else:
            # Efface les métadonnées de désactivation si on réactive
            update_dict["$unset"] = {
                "disabled_reason": "",
                "disabled_by": "",
                "disabled_at": ""
            }

        if "$unset" in update_dict:
            set_dict = {}
            for k, v in update_dict.items():
                if k != "$unset":
                    set_dict[k] = v
            result = self.collection.update_one(
                {"model_id": model_id},
                {
                    "$set": set_dict,
                    "$unset": update_dict["$unset"]
                }
            )
        else:
            result = self.collection.update_one(
                {"model_id": model_id},
                {"$set": update_dict}
            )
        return result.modified_count > 0
