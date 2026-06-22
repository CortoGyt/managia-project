from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from bson import ObjectId
from bson.errors import InvalidId
from fastApiProject.app.models.organismes_model import Organisme, OrganismeCreate, OrganismeUpdate
from fastApiProject.app.models.admin_assignment_model import (
    AdminAssignmentLink, AdminAssignmentCreate, AdminAssignmentNone,
    AdminAssignment, AdminDisplay
)
from fastApiProject.app.api.dependencies import get_current_superadmin
from fastApiProject.app.models.users_model import UserDisplay
from fastApiProject.app.core.logger import get_logger
from fastApiProject.app.core.exceptions import ResourceNotFoundException
from fastApiProject.app.services.organisme_service import organisme_service
from fastApiProject.app.services.preferences_service import preferences_service
from fastApiProject.app.services.group_service import GroupService
from fastApiProject.app.models.group_model import GroupCreate, GroupDisplay

router = APIRouter()

logger = get_logger(__name__)
group_service = GroupService()

@router.post("/", response_model=dict, status_code=201)
async def create_organisme(org_create: OrganismeCreate, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Crée un nouvel organisme avec assignation optionnelle d'admin.

    Admin assignment modes:
    - link_existing: Link existing admin user to new org
    - create_new: Create new admin user and link to new org
    - none: Create org without admin (can add later)

    Args:
        org_create (OrganismeCreate): Organisme data with optional admin_assignment
        user (UserDisplay): Current superadmin user

    Returns:
        dict: Created organisation with admin links

    Raises:
        HTTPException: If validation fails or database error occurs
    """
    created_org_id = None
    try:
        # Pre-validate admin assignment before creating org to avoid partial creation.
        admin_assignment = org_create.admin_assignment
        if isinstance(admin_assignment, AdminAssignmentCreate):
            try:
                organisme_service.users_crud.get_user_by_email(admin_assignment.email)
                raise ValueError("An account with this admin email already exists")
            except ResourceNotFoundException:
                pass

        elif isinstance(admin_assignment, AdminAssignmentLink):
            candidate_admin = organisme_service.users_crud.get_user(admin_assignment.admin_user_id)
            if not candidate_admin:
                raise ValueError(f"Admin user not found: {admin_assignment.admin_user_id}")

            candidate_roles = candidate_admin.get("roles", [])
            has_admin_role = "Admin" in candidate_roles or "SuperAdmin" in candidate_roles
            if not has_admin_role:
                raise ValueError(
                    f"User {admin_assignment.admin_user_id} does not have Admin or SuperAdmin role"
                )

        # Extract org data (excluding admin_assignment)
        org_data = {
            "nom": org_create.nom,
            "adresse": org_create.adresse,
            "ville": org_create.ville,
            "code_postal": org_create.code_postal,
            "contact": org_create.contact
        }

        result = organisme_service.create_organisme(org_data)
        org_id = result.get("_id")
        created_org_id = org_id

        # Create default preferences for the new organisation
        try:
            await preferences_service.create_default_preferences(org_id)
            logger.info(f"Default preferences created for org {org_id}")
        except Exception as e:
            logger.warning(f"Failed to create default preferences for org {org_id}: {e}")

        # Handle admin assignment if provided
        if admin_assignment:

            if isinstance(admin_assignment, AdminAssignmentLink):
                result = organisme_service._link_existing_admin(org_id, admin_assignment.admin_user_id)
                logger.info(f"Org {org_id} created with linked admin {admin_assignment.admin_user_id}")

            elif isinstance(admin_assignment, AdminAssignmentCreate):
                result = organisme_service._create_and_link_new_admin(org_id, admin_assignment)
                logger.info(f"Org {org_id} created with new admin {admin_assignment.email}")

            elif isinstance(admin_assignment, AdminAssignmentNone):
                logger.info(f"Org {org_id} created without admin assignment")

        return result

    except ValueError as e:
        if created_org_id:
            try:
                organisme_service.delete_organisme(created_org_id)
                logger.warning(f"Rolled back org {created_org_id} after admin assignment validation failure")
            except Exception as rollback_error:
                logger.error(f"Rollback failed for org {created_org_id}: {rollback_error}")
        logger.error(f"Validation error creating organisme: {e}")
        raise HTTPException(status_code=400, detail=str(e))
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


# Admin Management Endpoints

@router.get("/{org_id}/admins", response_model=List[dict])
async def get_org_admins(org_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Get all admins linked to an organisation.

    Args:
        org_id: Organisation ObjectId as string
        user: Current superadmin user

    Returns:
        List[dict]: Admin users with is_primary flag

    Raises:
        HTTPException: If org not found or error occurs
    """
    try:
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        admins = organisme_service.get_org_admins(org_id)
        return admins
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching org admins: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching admins")


@router.post("/{org_id}/admins", response_model=dict)
async def add_admin_to_org(org_id: str, admin_user_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Add existing admin to organisation (post-creation).

    Args:
        org_id: Organisation ObjectId as string
        admin_user_id: Admin user ObjectId as string
        user: Current superadmin user

    Returns:
        dict: Updated organisation

    Raises:
        HTTPException: If user doesn't exist or validation fails
    """
    try:
        ObjectId(org_id)
        ObjectId(admin_user_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.add_admin_to_org(org_id, admin_user_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error adding admin to org: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while adding admin")


@router.delete("/{org_id}/admins/{admin_user_id}", response_model=dict)
async def remove_admin_from_org(org_id: str, admin_user_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Remove admin from organisation with last-admin protection.

    Args:
        org_id: Organisation ObjectId as string
        admin_user_id: Admin user ObjectId as string
        user: Current superadmin user

    Returns:
        dict: Updated organisation

    Raises:
        HTTPException: If removal violates last-admin rule
    """
    try:
        ObjectId(org_id)
        ObjectId(admin_user_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.remove_admin_from_org(org_id, admin_user_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error removing admin from org: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while removing admin")


@router.post("/{org_id}/admins/{admin_user_id}/transfer-primary", response_model=dict)
async def transfer_primary_admin(org_id: str, admin_user_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Transfer primary admin role to different admin.

    Args:
        org_id: Organisation ObjectId as string
        admin_user_id: Admin user ObjectId as string
        user: Current superadmin user

    Returns:
        dict: Updated organisation

    Raises:
        HTTPException: If new primary admin not linked to org
    """
    try:
        ObjectId(org_id)
        ObjectId(admin_user_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.transfer_primary_admin(org_id, admin_user_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error transferring primary admin: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while transferring primary admin")


@router.get("/admin-candidates", response_model=List[dict])
async def list_eligible_admins(user: UserDisplay = Depends(get_current_superadmin)):
    """
    Get list of users eligible to be admins (with Admin role).

    Args:
        user: Current superadmin user

    Returns:
        List[dict]: Admin-capable users

    Raises:
        HTTPException: If error occurs
    """
    try:
        admins = organisme_service.list_eligible_admins()
        return admins
    except Exception as e:
        logger.error(f"Error fetching eligible admins: {e}")
        raise HTTPException(status_code=500, detail="An error occurred while fetching eligible admins")
