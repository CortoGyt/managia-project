from fastapi import APIRouter, HTTPException, status, Security
from fastapi.responses import JSONResponse
from app.api.dependencies import get_current_user, require_roles
from app.services.user_service import UserService
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from app.core.logger import get_logger
from typing import List
import json


router = APIRouter()
logger = get_logger(__name__)

user_service = UserService()


def serialize_user_response(user):
    """
    Serialize a UserDisplay object to JSON with field names (not aliases).
    Handles single users or lists of users.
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
    Récupère les détails de l'utilisateur actuellement authentifié.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplay: Les détails de l'utilisateur actuellement authentifié.

    """
    logger.info(f"[users/me] Returning user: {current_user.email}")
    logger.info(f"  - roles: {current_user.roles}")
    logger.info(f"  - organism_id (raw): {current_user.organism_id} (type: {type(current_user.organism_id)})")

    # Use JSONResponse with by_alias=False to ensure field names (not aliases) appear in JSON
    user_dict = current_user.model_dump(by_alias=False)
    logger.info(f"  - Full user object (by_alias=False): {user_dict}")

    return JSONResponse(content=user_dict)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, current_user: UserDisplay = Security(require_roles("SuperAdmin", "Admin"))):
    """
    Enregistre un nouvel utilisateur et renvoie les détails de l'utilisateur créé.

    Args:
        user_data (UserCreate): Données de l'utilisateur à créer, validées par le modèle UserCreate.


    Returns:
        UserDisplay: Les données de l'utilisateur créé.
    """
    user = user_service.create_user(user_data)
    return JSONResponse(content=serialize_user_response(user))


@router.get("/")
async def read_all_users(current_user=Security(require_roles("SuperAdmin", "Admin"))):
    """
    Récupère tous les utilisateurs de la base de données.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        List[UserDisplay]: La liste des utilisateurs de la base de données.

    Raises:
        HTTPException: Si l'utilisateur n'est pas authentifié.

    """
    users = user_service.get_all_users()
    return JSONResponse(content=serialize_user_response(users))


@router.get("/by-email")
async def read_user_by_email(email: str, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    """
    Récupère un utilisateur par son adresse email.

    Args:
        email (str): L'adresse email de l'utilisateur à récupérer.
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplay: Les données de l'utilisateur récupéré.

    Raises:
        HTTPException: Si l'utilisateur n'est pas authentifié.

    """
    user = user_service.get_user_by_email(email)
    return JSONResponse(content=serialize_user_response(user))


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


@router.put("/update/{email}")
async def update_user(email: str, user_data: UserUpdate, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))):
    """
    Met à jour les données d'un utilisateur.
    @param email:
    @param user_data:
    @param current_user:
    @return:

    Args:
        user_id (str): L'ID de l'utilisateur à mettre à jour.
        user_data (UserUpdate): Les données à mettre à jour, validées par le modèle UserUpdate.
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplay: Les données de l'utilisateur mis à jour.

    """
    user = user_service.update_user(email, user_data)
    return JSONResponse(content=serialize_user_response(user))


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


@router.post("/set_inactive/{email}")
async def set_user_inactive(email: str, current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))):
    """
    Définit l'utilisateur comme inactif.

    Args:
        email (str): L'email de l'utilisateur à définir comme inactif.
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        dict: Un message indiquant que l'utilisateur a été défini comme inactif.
    """
    user_service.set_user_inactive(email)
    return {"message": "User set as inactive"}
