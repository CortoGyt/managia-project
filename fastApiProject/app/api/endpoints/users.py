
from app.api.dependencies import get_current_user, require_roles
from app.core.logger import get_logger
from app.models.users_model import UserCreate, UserDisplay
from app.services.user_service import UserService
from fastapi import APIRouter, Security, status
from fastapi.responses import JSONResponse

router = APIRouter()
logger = get_logger(__name__)

user_service = UserService()


def serialize_user_response(user):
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
async def read_users_me(current_user: UserDisplay = Security(get_current_user)):
    """
    Retourne les informations de l'utilisateur connecté, enrichies avec le nom de son
    organisation et les groupes dont il est membre.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplayEnhanced: Détails de l'utilisateur avec organism_name et group_names.
    """
    logger.info(f"[users/me] Récupération des données enrichies pour : {current_user.email}")
    enhanced_user = user_service.get_current_user_enhanced(current_user.email)
    logger.info(f"  - Utilisateur enrichi renvoyé : org_name={enhanced_user.organism_name}, groups_count={len(enhanced_user.group_names)}")

    user_dict = enhanced_user.model_dump(by_alias=False)
    return JSONResponse(content=user_dict)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, current_user: UserDisplay = Security(require_roles("SuperAdmin"))):
    """
    Enregistre un nouvel utilisateur et renvoie les détails de l'utilisateur créé.

    Args:
        user_data (UserCreate): Données de l'utilisateur à créer, validées par le modèle UserCreate.


    Returns:
        UserDisplay: Les données de l'utilisateur créé.
    """
    user = user_service.create_user(user_data)
    content = serialize_user_response(user)
    # Mail désactivé : renvoie le lien d'activation (sinon `activation_path` est absent)
    content.update(user_service.activation_extra(user_data.email))
    return JSONResponse(content=content)


@router.delete("/delete/{user_id}", response_model=bool)
async def delete_user_by_id(user_id: str, current_user=Security(require_roles("SuperAdmin"))):
    """
    Supprime un utilisateur de la base de données.

    Args:
        user_id (str): L'ID de l'utilisateur à supprimer.
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        bool: True si la suppression a réussi, False sinon.

    Raises:
        HTTPException: Si l'utilisateur n'est pas authentifié.

    """
    return user_service.delete_user(user_id)


@router.post("/login")
async def login_user(current_user: UserDisplay = Security(get_current_user)):
    """
    Met à jour l'état en ligne de l'utilisateur lors de la connexion.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplay: Les détails de l'utilisateur actuellement authentifié.

    """
    user_service.set_user_active(current_user.email)
    user = user_service.get_user_by_email(current_user.email)
    return JSONResponse(content=serialize_user_response(user))
