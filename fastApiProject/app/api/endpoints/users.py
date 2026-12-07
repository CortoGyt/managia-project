
from app.api.dependencies import exiger_roles, obtenir_utilisateur_courant
from app.core.audit import AuditAction, AuditResult, construire_trace_audit
from app.core.logger import get_logger
from app.models.users_model import UserCreate, UserDisplay
from app.services.user_service import UserService
from fastapi import APIRouter, Security, status
from fastapi.responses import JSONResponse

router = APIRouter()
logger = get_logger(__name__)

user_service = UserService()


def serialiser_reponse_utilisateur(user):
    """
    Sérialise un objet UserDisplay en JSON avec les noms de champs (pas les alias).
    Gère un utilisateur unique ou une liste d'utilisateurs.
    """
    if isinstance(user, list):
        result = []
        for u in user:
            if isinstance(u, UserDisplay):
                result.append(u.model_dump(by_alias=False))
            else:
                result.append(u)
        return result
    elif isinstance(user, UserDisplay):
        return user.model_dump(by_alias=False)
    return user


@router.get("/users/me")
async def lire_mon_profil(current_user: UserDisplay = Security(obtenir_utilisateur_courant)):
    """
    Retourne les informations de l'utilisateur connecté, enrichies avec le nom de son
    organisation et les groupes dont il est membre.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplayEnhanced: Détails de l'utilisateur avec organism_name et group_names.
    """
    logger.info(f"[users/me] Récupération des données enrichies pour : {current_user.email}")
    enhanced_user = user_service.obtenir_utilisateur_courant_enrichi(current_user.email)
    logger.info(f"  - Utilisateur enrichi renvoyé : org_name={enhanced_user.organism_name}, groups_count={len(enhanced_user.group_names)}")

    user_dict = enhanced_user.model_dump(by_alias=False)
    return JSONResponse(content=user_dict)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def inscrire_utilisateur(user_data: UserCreate, current_user: UserDisplay = Security(exiger_roles("SuperAdmin"))):
    """
    Enregistre un nouvel utilisateur et renvoie les détails de l'utilisateur créé.

    Args:
        user_data (UserCreate): Données de l'utilisateur à créer, validées par le modèle UserCreate.


    Returns:
        UserDisplay: Les données de l'utilisateur créé.
    """
    try:
        # Mêmes contrôles que /users/management/create : organisme existant, hiérarchie des rôles,
        # Admin ajouté à la liste de son organisme
        user = user_service.creer_utilisateur_gere(current_user.email, user_data)
    except Exception as e:
        # VOLONTAIRE : capture large pour laisser une trace de la tentative avant la relance (raise nu)
        logger.warning(construire_trace_audit(
            action=AuditAction.USER_CREATE,
            actor_email=current_user.email,
            target=user_data.email,
            org_id=user_data.organism_id,
            result=AuditResult.FAILURE,
            error_reason=str(e),
        ))
        raise
    logger.info(construire_trace_audit(
        action=AuditAction.USER_CREATE,
        actor_email=current_user.email,
        target=user_data.email,
        org_id=user_data.organism_id,
        details={"roles": ",".join(user_data.roles)},
        result=AuditResult.SUCCESS,
    ))
    content = serialiser_reponse_utilisateur(user)
    # Mail désactivé : renvoie le lien d'activation (sinon `activation_path` est absent)
    content.update(user_service.obtenir_extra_activation(user_data.email))
    return JSONResponse(content=content)
