from app.core.logger import get_logger
from app.crud.usage_crud import UsageCRUD
from app.services.base import ServiceBase

logger = get_logger(__name__)

TYPES_AFFICHES = {"text": "Text", "image": "Image", "video": "Video"}


class StatsService(ServiceBase):
    def __init__(self):
        super().__init__()
        self.usage = UsageCRUD()

    async def get_global_usage(self, user_email: str) -> list:
        """Consommation de l'utilisateur par modèle, lue dans le registre. Les coûts sont des prix facturés en
        euros. Une comparaison compte comme du texte, avec une ligne par modèle comparé."""
        par_modele = {}
        for item in self.usage.items_utilisateur(user_email):
            cle = (item["modelused"], TYPES_AFFICHES.get(item["type"], "Text"))
            if cle not in par_modele:
                par_modele[cle] = {"total_cost": 0.0, "total_tokens": 0, "request_count": 0}
            par_modele[cle]["total_cost"] += item["cost"]
            par_modele[cle]["total_tokens"] += item["total_tokens"]
            par_modele[cle]["request_count"] += 1

        resume = []
        for (modele, type_affiche), totaux in par_modele.items():
            resume.append(
                {
                    "model": modele,
                    "type": type_affiche,
                    "total_cost": round(totaux["total_cost"], 4),
                    "total_tokens": totaux["total_tokens"],
                    "request_count": totaux["request_count"],
                }
            )
        return resume
