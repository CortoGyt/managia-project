from app.api.dependencies import exiger_roles, obtenir_utilisateur_courant
from app.core.audit import AuditAction, tracer_audit
from app.core.logger import get_logger
from app.crud.preferences_crud import preferences_crud
from app.models.model_model import ModelConfigCreate
from app.models.users_model import UserDisplay
from app.services.model_service import ModelService
from fastapi import APIRouter, Security, status

logger = get_logger(__name__)
router = APIRouter()
model_service = ModelService()


def _tracer(action, current_user, cible=None, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    """
    tracer_audit(logger, action, current_user.email, cible, org_id, details, erreur)


def _ids_modeles_autorises_pour(current_user: UserDisplay) -> list[str] | None:
    """
    Renvoie les model_id autorisés pour l'organisme de current_user, ou None si
    current_user est Admin/SuperAdmin (pas de restriction : ces rôles ont besoin du
    catalogue complet pour l'allocation de modèles aux organismes/sessions).

    Utilisé par /models/active et /models/active/{model_type} pour éviter qu'un Formé
    ou un Formateur ne récupère le catalogue de TOUS les organismes : scope sur les modèles réellement autorisés pour son
    organisme plutôt qu'un simple refus d'accès, pour ne pas casser
    reactapp/src/hooks/fetchModelHistory.tsx (appelé par tous les rôles).
    """
    if "SuperAdmin" in current_user.roles or "Admin" in current_user.roles:
        return None
    return preferences_crud.obtenir_modeles_autorises_organisme_sync(current_user.organism_id or "")


@router.post("/", status_code=status.HTTP_201_CREATED)
async def ajouter_modele(config: ModelConfigCreate, current_user=Security(exiger_roles("SuperAdmin"))):
    # Ni l'endpoint ni les options (propres au fournisseur) ne sont journalisés
    details = {"name": config.name, "provider": config.provider, "type": config.type, "is_active": config.is_active}
    try:
        inserted_id = await model_service.creer_modele(config.model_dump())
    except Exception as e:
        _tracer(AuditAction.MODEL_CREATE, current_user, config.model_id, details=details, erreur=e)
        raise
    details["id"] = inserted_id
    _tracer(AuditAction.MODEL_CREATE, current_user, config.model_id, details=details)
    return {"message": "Modèle configuré avec succès", "id": inserted_id}


@router.get("/")
async def obtenir_tous_les_modeles(current_user=Security(exiger_roles("SuperAdmin", "Admin"))):
    return await model_service.obtenir_tous_les_modeles()


@router.get("/active")
async def obtenir_tous_les_modeles_actifs(current_user: UserDisplay = Security(obtenir_utilisateur_courant)):
    allowed_model_ids = _ids_modeles_autorises_pour(current_user)
    return model_service.obtenir_modeles_actifs(allowed_model_ids)


@router.get("/active/{model_type}")
async def obtenir_modeles_actifs(model_type: str, current_user: UserDisplay = Security(obtenir_utilisateur_courant)):
    allowed_model_ids = _ids_modeles_autorises_pour(current_user)
    return model_service.obtenir_modeles_actifs_par_type(model_type, allowed_model_ids)
