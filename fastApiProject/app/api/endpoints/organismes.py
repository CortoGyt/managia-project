from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import PyMongoError
from app.models.organismes_model import Organisme, OrganismeCreate, OrganismeUpdate
from app.models.admin_assignment_model import (
    AdminAssignmentLink, AdminAssignmentCreate, AdminAssignmentNone,
    AdminAssignment, AdminDisplay
)
from app.api.dependencies import get_current_superadmin
from app.models.users_model import UserDisplay
from app.core.logger import get_logger
from app.core.exceptions import ResourceNotFoundException
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.services.organisme_service import organisme_service
from app.services.preferences_service import preferences_service
from app.services.group_service import GroupService
from app.models.group_model import GroupCreate, GroupDisplay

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
            "contact": org_create.contact,
            "org_code": org_create.org_code
        }

        result = organisme_service.create_organisme(org_data)
        org_id = result.get("_id")
        created_org_id = org_id

        # Create default preferences for the new organisation
        try:
            await preferences_service.create_default_preferences(org_id)
            logger.info(f"Default preferences created for org {org_id}")
        except HTTPException:
            # Best-effort: log but don't fail org creation if preferences fail
            logger.warning(f"Failed to create default preferences for org {org_id}")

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

        # Audit log for successful creation
        admin_mode = "none"
        if isinstance(admin_assignment, AdminAssignmentLink):
            admin_mode = "link_existing"
        elif isinstance(admin_assignment, AdminAssignmentCreate):
            admin_mode = "create_new"

        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_CREATE,
            actor_email=user.email,
            target=org_create.nom,
            org_id=org_id,
            details={"admin_mode": admin_mode},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result

    except ValueError as e:
        if created_org_id:
            try:
                organisme_service.delete_organisme(created_org_id)
                logger.warning(f"Rolled back org {created_org_id} after admin assignment validation failure")
            except (HTTPException, PyMongoError):
                # Log rollback error but don't interrupt main error handling
                logger.error(f"Rollback failed for org {created_org_id}")

            try:
                await preferences_service.delete_org_preferences(created_org_id)
                logger.warning(f"Rolled back preferences for org {created_org_id} after admin assignment validation failure")
            except Exception:
                # Log rollback error but don't interrupt main error handling
                logger.error(f"Rollback failed for preferences of org {created_org_id}")

        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_CREATE,
            actor_email=user.email,
            target=org_create.nom,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)

        logger.error(f"Validation error creating organisme: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    # HTTPException from service layer propagates naturally through FastAPI exception handler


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
    return organisme_service.list_organismes()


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

        # Audit log for successful update
        updated_fields = []
        for k, v in update_data.model_dump(exclude_unset=True).items():
            if v is not None:
                updated_fields.append(k)
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_UPDATE,
            actor_email=user.email,
            target=org_id,
            details={"fields_changed": ",".join(updated_fields)},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return updated
    except HTTPException:
        raise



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

        # Audit log for successful deletion
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_DELETE,
            actor_email=user.email,
            target=org_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return {"message": "Organisme supprimé"}
    except HTTPException:
        raise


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

    # Audit log for group addition
    audit_msg = build_audit_log(
        action=AuditAction.ORGANISME_GROUP_ADD,
        actor_email=user.email,
        org_id=org_id,
        target=group.name,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return created

@router.get("/{org_id}/groups", response_model=List[GroupDisplay])
async def list_groups(org_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """Liste les groupes d'un organisme."""
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    return group_service.list_groups(org_id, user)

@router.delete("/{org_id}/groups/{group_name}", status_code=204)
async def delete_group(org_id: str, group_name: str, user: UserDisplay = Depends(get_current_superadmin)):
    """Supprime un groupe d'un organisme."""
    try:
        # Validate ObjectId format
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    deleted = group_service.delete_group_by_name(org_id, group_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")

    # Audit log for group deletion
    audit_msg = build_audit_log(
        action=AuditAction.ORGANISME_GROUP_DELETE,
        actor_email=user.email,
        org_id=org_id,
        target=group_name,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return None


# Admin Management Endpoints

@router.get("/{org_id}/admins", response_model=List[AdminDisplay])
async def get_org_admins(org_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Get all admins linked to an organisation.

    Args:
        org_id: Organisation ObjectId as string
        user: Current superadmin user

    Returns:
        List[AdminDisplay]: Admin users with prenom, nom, and is_primary flag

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

        # Audit log for admin addition
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_ADMIN_ADD,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except ValueError as e:
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_ADMIN_ADD,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=400, detail=str(e))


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

        # Audit log for admin removal
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_ADMIN_REMOVE,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except ValueError as e:
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_ADMIN_REMOVE,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=400, detail=str(e))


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

        # Audit log for primary admin transfer
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_ADMIN_PRIMARY_TRANSFER,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except ValueError as e:
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_ADMIN_PRIMARY_TRANSFER,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=400, detail=str(e))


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
    admins = organisme_service.list_eligible_admins()
    return admins
