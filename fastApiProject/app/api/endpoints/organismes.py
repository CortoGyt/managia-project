from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from bson import ObjectId
from bson.errors import InvalidId
from app.models.organismes_model import Organisme, OrganismeUpdate
from app.api.dependencies import get_current_superadmin
from app.models.users_model import UserDisplay
from app.core.logger import get_logger
from app.services.organisme_service import organisme_service
from app.services.group_service import GroupService
from app.models.group_model import GroupCreate, GroupDisplay

router = APIRouter()

logger = get_logger(__name__)
group_service = GroupService()

@router.post("/", response_model=dict)
async def create_organisme(org: Organisme, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Crée un nouvel organisme dans la base de données.

    Cette opération est strictement réservée aux administrateurs possédant
    le rôle SuperAdmin.

    Args:
        org (Organisme): Les données de l'organisme à créer (nom, adresse, etc.).
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité.

    Raises:
        HTTPException: Si l'utilisateur n'est pas autorisé ou si l'insertion échoue.

    Returns:
        dict: Un dictionnaire contenant les informations de l'organisme créé, incluant son identifiant unique.
    """
    try:
        result = organisme_service.create_organisme(org.model_dump())
        return result
    except Exception as e:
        logger.error(f"Error creating organisme: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while creating the organisme")


@router.get("/", response_model=List[dict])
async def list_organismes(user=Depends(get_current_superadmin)):
    """
    Récupère la liste exhaustive de tous les organismes enregistrés.

    Args:
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité (SuperAdmin requis).

    Raises:
        HTTPException: En cas d'erreur lors de la récupération des données en base.

    Returns:
        List[dict]: Une liste de dictionnaires représentant chaque organisme.
    """
    try:
        return organisme_service.list_organismes()
    except Exception as e:
        logger.error(f"Error listing organismes: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching organismes")


@router.get("/{org_id}", response_model=dict)
async def get_organisme(org_id: str, user=Depends(get_current_superadmin)):
    """
    Récupère les informations détaillées d'un organisme spécifique par son ID.

    Args:
        org_id (str): L'identifiant unique de l'organisme.
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité.

    Raises:
        HTTPException: Si l'identifiant fourni ne correspond à aucun organisme (404).
        HTTPException: En cas d'erreur de requête ou de format d'ID.

    Returns:
        dict: Les données de l'organisme trouvé.
    """
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        org = organisme_service.get_organisme(org_id)
        if not org:
            raise HTTPException(status_code=404, detail="Organisme non trouvé")
        return org
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching organisme {org_id}: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching the organisme")


@router.put("/{org_id}", response_model=dict)
async def update_organisme(org_id: str, update_data: OrganismeUpdate, user=Depends(get_current_superadmin)):
    """
    Met à jour partiellement ou totalement les informations d'un organisme.

    Args:
        org_id (str): L'identifiant unique de l'organisme à modifier.
        update_data (OrganismeUpdate): Les champs à mettre à jour.
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité.

    Raises:
        HTTPException: Si l'organisme n'existe pas ou si la validation des données échoue.

    Returns:
        dict: Les données de l'organisme après mise à jour.
    """
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        updated = organisme_service.update_organisme(org_id, update_data)
        if not updated:
            raise HTTPException(status_code=404, detail="Organisme non trouvé")
        return updated
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating organisme {org_id}: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while updating the organisme")


@router.delete("/{org_id}", response_model=dict)
async def delete_organisme(org_id: str, user=Depends(get_current_superadmin)):
    """
    Supprime définitivement un organisme de la base de données.

    Args:
        org_id (str): L'identifiant unique de l'organisme à supprimer.
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité.

    Raises:
        HTTPException: Si aucun organisme n'est trouvé avec cet identifiant (404).
        HTTPException: En cas d'erreur lors de la suppression en base.

    Returns:
        dict: Un message confirmant la suppression de l'organisme.
    """
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.delete_organisme(org_id)
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Organisme non trouvé")
        return {"message": "Organisme supprimé"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting organisme {org_id}: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while deleting the organisme")
        raise HTTPException(status_code=500, detail="An error occurred while deleting the organisme")


@router.post("/{org_id}/groups", response_model=GroupDisplay)
async def add_group(org_id: str, group: GroupCreate, user: UserDisplay = Depends(get_current_superadmin)):
    """Ajoute un groupe à un organisme."""
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    # Check organism existence
    org = organisme_service.get_organisme(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")
    created = group_service.add_group(org_id, group.name)
    return created

@router.get("/{org_id}/groups", response_model=List[GroupDisplay])
async def list_groups(org_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """Liste les groupes d'un organisme."""
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    return group_service.list_groups(org_id)

@router.delete("/{org_id}/groups/{group_name}", status_code=204)
async def delete_group(org_id: str, group_name: str, user: UserDisplay = Depends(get_current_superadmin)):
    """Supprime un groupe d'un organisme."""
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    deleted = group_service.delete_group(org_id, group_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")
    return None
