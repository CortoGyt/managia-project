from fastapi import APIRouter, HTTPException, status, Security
from app.api.dependencies import get_current_user, check_user_role
from app.services.user_service import UserService
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from app.core.logger import get_logger
from typing import List


router = APIRouter()
logger = get_logger(__name__)

user_service = UserService()


@router.get("/users/me", response_model=UserDisplay)
async def read_users_me(current_user: UserDisplay = Security(get_current_user)):
    """
    Récupère les détails de l'utilisateur actuellement authentifié.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplay: Les détails de l'utilisateur actuellement authentifié.

    """
    return current_user


@router.post("/register", response_model=UserDisplay, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, current_user: UserDisplay = Security(get_current_user)):
    """
    Enregistre un nouvel utilisateur et renvoie les détails de l'utilisateur créé.

    Args:
        user_data (UserCreate): Données de l'utilisateur à créer, validées par le modèle UserCreate.


    Returns:
        UserDisplay: Les données de l'utilisateur créé.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin"])

    return user_service.create_user(user_data)


@router.get("/", response_model=List[UserDisplay])
async def read_all_users(current_user=Security(get_current_user)):
    """
    Récupère tous les utilisateurs de la base de données.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        List[UserDisplay]: La liste des utilisateurs de la base de données.

    Raises:
        HTTPException: Si l'utilisateur n'est pas authentifié.

    """
    check_user_role(current_user, ["SuperAdmin", "Admin"])

    return user_service.get_all_users()


@router.get("/by-email", response_model=UserDisplay)
async def read_user_by_email(email: str, current_user=Security(get_current_user)):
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
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur", "Formé"])

    return user_service.get_user_by_email(email)


@router.delete("/delete/{user_id}", response_model=bool)
async def delete_user_by_id(user_id: str, current_user=Security(get_current_user)):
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
    check_user_role(current_user, ["SuperAdmin"])

    return user_service.delete_user(user_id)


@router.put("/update/{email}", response_model=UserDisplay)
async def update_user(email: str, user_data: UserUpdate, current_user=Security(get_current_user)):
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

    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur"])

    return user_service.update_user(email, user_data)


@router.post("/login", response_model=UserDisplay)
async def login_user(current_user: UserDisplay = Security(get_current_user)):
    """
    Met à jour l'état en ligne de l'utilisateur lors de la connexion.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        UserDisplay: Les détails de l'utilisateur actuellement authentifié.

    """
    user_service.set_user_active(current_user.email)
    return user_service.get_user_by_email(current_user.email)


@router.post("/set_inactive/{email}")
async def set_user_inactive(email: str, current_user=Security(get_current_user)):
    """
    Définit l'utilisateur comme inactif.

    Args:
        email (str): L'email de l'utilisateur à définir comme inactif.
        current_user (UserDisplay): L'utilisateur actuellement authentifié.

    Returns:
        dict: Un message indiquant que l'utilisateur a été défini comme inactif.
    """
    check_user_role(current_user, ["SuperAdmin", "Admin", "Formateur", "Formé"])

    user_service.set_user_inactive(email)
    return {"message": "User set as inactive"}
