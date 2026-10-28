
from app.api.dependencies import get_current_superadmin
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.core.logger import get_logger
from app.models.admin_assignment_model import (
    AdminAssignmentCreate,
    AdminAssignmentLink,
    AdminDisplay,
)
from app.models.group_model import GroupCreate, GroupDisplay
from app.models.organismes_model import OrganismeCreate, OrganismeUpdate
from app.models.users_model import UserDisplay
from app.services.group_service import GroupService
from app.services.organisme_service import organisme_service
from app.services.user_service import UserService
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()

logger = get_logger(__name__)
user_service = UserService()
group_service = GroupService()

@router.post("/", response_model=dict, status_code=201)
async def create_organisme(org_create: OrganismeCreate, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Crée un nouvel organisme avec assignation optionnelle d'admin.

    Modes d'assignation d'admin :
    - link_existing : lie un administrateur existant au nouvel organisme
    - create_new : crée un nouvel administrateur et le lie au nouvel organisme
    - none : crée l'organisme sans administrateur (peut être ajouté plus tard)

    Args:
        org_create (OrganismeCreate): Données de l'organisme, avec admin_assignment optionnel
        user (UserDisplay): Super administrateur actuel

    Returns:
        dict: Organisme créé avec les liens d'administrateur

    Raises:
        HTTPException: Si la validation échoue ou en cas d'erreur de base de données
    """
    admin_assignment = org_create.admin_assignment
    try:
        result = await organisme_service.creer_organisme_complet(org_create)
    except ValueError as e:
        audit_msg = build_audit_log(
            action=AuditAction.ORGANISME_CREATE,
            actor_email=user.email,
            target=org_create.nom,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)

        logger.error(f"Erreur de validation lors de la création de l'organisme : {e}")
        raise HTTPException(status_code=400, detail=str(e))

    admin_mode = "none"
    if isinstance(admin_assignment, AdminAssignmentLink):
        admin_mode = "link_existing"
    elif isinstance(admin_assignment, AdminAssignmentCreate):
        admin_mode = "create_new"
        # Mail d'activation (simulé si MAIL_ENABLED est désactivé) ; dans ce cas le lien est
        # renvoyé au SuperAdmin dans `activation_path` pour qu'il le transmette à l'admin.
        activation_extra = user_service.send_activation_email(admin_assignment.email)
        if activation_extra:
            result = {**result, **activation_extra}

    audit_msg = build_audit_log(
        action=AuditAction.ORGANISME_CREATE,
        actor_email=user.email,
        target=org_create.nom,
        org_id=result.get("_id"),
        details={"admin_mode": admin_mode},
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return result


@router.get("/", response_model=list[dict])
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


@router.get("/admin-candidates", response_model=list[dict])
async def list_eligible_admins(user: UserDisplay = Depends(get_current_superadmin)):
    """
    Récupère la liste des utilisateurs éligibles pour être administrateurs (avec le rôle Admin).

    Args:
        user: Super administrateur actuel

    Returns:
        List[dict]: Utilisateurs pouvant être administrateurs

    Raises:
        HTTPException: En cas d'erreur
    """
    admins = organisme_service.list_eligible_admins()
    return admins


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
        # Valide le format ObjectId
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    org = organisme_service.get_organisme(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")
    return org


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
        # Valide le format ObjectId
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    updated = organisme_service.update_organisme(org_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")

    # Journal d'audit pour la mise à jour réussie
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



@router.delete(
    "/{org_id}",
    response_model=dict,
    responses={409: {"description": "L'organisme est référencé par des factures (brouillons ou émises)"}},
)
async def delete_organisme(org_id: str, user=Depends(get_current_superadmin)):
    """
    Supprime définitivement un organisme de la base de données.

    Args:
        org_id (str): L'identifiant unique de l'organisme à supprimer.
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité.

    Raises:
        HTTPException: Si aucun organisme n'est trouvé avec cet identifiant (404).
        HTTPException: Si des factures référencent l'organisme (409).
        HTTPException: En cas d'erreur lors de la suppression en base.

    Returns:
        dict: Un message confirmant la suppression de l'organisme.
    """
    try:
        # Valide le format ObjectId
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    result = organisme_service.delete_organisme(org_id)
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")

    # Journal d'audit pour la suppression réussie
    audit_msg = build_audit_log(
        action=AuditAction.ORGANISME_DELETE,
        actor_email=user.email,
        target=org_id,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return {"message": "Organisme supprimé"}


@router.post("/{org_id}/groups", response_model=GroupDisplay)
async def add_group(org_id: str, group: GroupCreate, user: UserDisplay = Depends(get_current_superadmin)):
    """Ajoute un groupe à un organisme."""
    try:
        # Valide le format ObjectId
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    # Vérifie l'existence de l'organisme
    org = organisme_service.get_organisme(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")
    created = group_service.add_group(org_id, group.name)

    # Journal d'audit pour l'ajout du groupe
    audit_msg = build_audit_log(
        action=AuditAction.ORGANISME_GROUP_ADD,
        actor_email=user.email,
        org_id=org_id,
        target=group.name,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return created

@router.get("/{org_id}/groups", response_model=list[GroupDisplay])
async def list_groups(org_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """Liste les groupes d'un organisme."""
    try:
        # Valide le format ObjectId
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    return group_service.list_groups(org_id, user)

@router.delete("/{org_id}/groups/{group_name}", status_code=204)
async def delete_group(org_id: str, group_name: str, user: UserDisplay = Depends(get_current_superadmin)):
    """Supprime un groupe d'un organisme."""
    try:
        # Valide le format ObjectId
        ObjectId(org_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    deleted = group_service.delete_group_by_name(org_id, group_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Groupe non trouvé")

    # Journal d'audit pour la suppression du groupe
    audit_msg = build_audit_log(
        action=AuditAction.ORGANISME_GROUP_DELETE,
        actor_email=user.email,
        org_id=org_id,
        target=group_name,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)


# Endpoints de gestion des administrateurs

@router.get("/{org_id}/admins", response_model=list[AdminDisplay])
async def get_org_admins(org_id: str, user: UserDisplay = Depends(get_current_superadmin)):
    """
    Récupère tous les administrateurs liés à un organisme.

    Args:
        org_id: ObjectId de l'organisme sous forme de chaîne
        user: Super administrateur actuel

    Returns:
        List[AdminDisplay]: Utilisateurs administrateurs avec prenom, nom et l'indicateur is_primary

    Raises:
        HTTPException: Si l'organisme est introuvable ou en cas d'erreur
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
    Ajoute un administrateur existant à un organisme (après création).

    Args:
        org_id: ObjectId de l'organisme sous forme de chaîne
        admin_user_id: ObjectId de l'administrateur sous forme de chaîne
        user: Super administrateur actuel

    Returns:
        dict: Organisme mis à jour

    Raises:
        HTTPException: Si l'utilisateur n'existe pas ou si la validation échoue
    """
    try:
        ObjectId(org_id)
        ObjectId(admin_user_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.add_admin_to_org(org_id, admin_user_id)

        # Journal d'audit pour l'ajout de l'administrateur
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
    Retire un administrateur d'un organisme, avec protection du dernier administrateur.

    Args:
        org_id: ObjectId de l'organisme sous forme de chaîne
        admin_user_id: ObjectId de l'administrateur sous forme de chaîne
        user: Super administrateur actuel

    Returns:
        dict: Organisme mis à jour

    Raises:
        HTTPException: Si le retrait viole la règle du dernier administrateur
    """
    try:
        ObjectId(org_id)
        ObjectId(admin_user_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.remove_admin_from_org(org_id, admin_user_id)

        # Journal d'audit pour le retrait de l'administrateur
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
    Transfère le rôle d'administrateur principal à un autre administrateur.

    Args:
        org_id: ObjectId de l'organisme sous forme de chaîne
        admin_user_id: ObjectId de l'administrateur sous forme de chaîne
        user: Super administrateur actuel

    Returns:
        dict: Organisme mis à jour

    Raises:
        HTTPException: Si le nouvel administrateur principal n'est pas lié à l'organisme
    """
    try:
        ObjectId(org_id)
        ObjectId(admin_user_id)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Format d'ID invalide")

    try:
        result = organisme_service.transfer_primary_admin(org_id, admin_user_id)

        # Journal d'audit pour le transfert de l'administrateur principal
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
