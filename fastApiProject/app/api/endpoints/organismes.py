
from app.api.dependencies import obtenir_superadmin_courant
from app.core.audit import (
    AuditAction,
    AuditResult,
    champs_modifies,
    construire_trace_audit,
    lire_etat_avant,
)
from app.core.logger import get_logger
from app.models.admin_assignment_model import (
    AdminAssignmentCreate,
    AdminAssignmentLink,
    AdminDisplay,
)
from app.models.organismes_model import OrganismeCreate, OrganismeUpdate
from app.models.users_model import UserDisplay
from app.services.organisme_service import organisme_service
from app.services.user_service import UserService
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()

logger = get_logger(__name__)
user_service = UserService()

@router.post("/", response_model=dict, status_code=201)
async def creer_organisme(org_create: OrganismeCreate, user: UserDisplay = Depends(obtenir_superadmin_courant)):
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
        audit_msg = construire_trace_audit(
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
        obtenir_extra_activation = user_service.envoyer_mail_activation(admin_assignment.email)
        if obtenir_extra_activation:
            result = {**result, **obtenir_extra_activation}

    audit_msg = construire_trace_audit(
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
async def lister_organismes(user=Depends(obtenir_superadmin_courant)):
    """
    Récupère la liste exhaustive de tous les organismes enregistrés.

    Args:
        user (UserDisplay): L'utilisateur injecté par la dépendance de sécurité (SuperAdmin requis).

    Raises:
        HTTPException: En cas d'erreur lors de la récupération des données en base.

    Returns:
        List[dict]: Une liste de dictionnaires représentant chaque organisme.
    """
    return organisme_service.lister_organismes()


@router.get("/admin-candidates", response_model=list[dict])
async def lister_admins_eligibles(user: UserDisplay = Depends(obtenir_superadmin_courant)):
    """
    Récupère la liste des utilisateurs éligibles pour être administrateurs (avec le rôle Admin).

    Args:
        user: Super administrateur actuel

    Returns:
        List[dict]: Utilisateurs pouvant être administrateurs

    Raises:
        HTTPException: En cas d'erreur
    """
    admins = organisme_service.lister_admins_eligibles()
    return admins


@router.get("/{org_id}", response_model=dict)
async def obtenir_organisme(org_id: str, user=Depends(obtenir_superadmin_courant)):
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

    org = organisme_service.obtenir_organisme(org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")
    return org


@router.put("/{org_id}", response_model=dict)
async def mettre_a_jour_organisme(org_id: str, update_data: OrganismeUpdate, user=Depends(obtenir_superadmin_courant)):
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

    avant = lire_etat_avant(lambda: organisme_service.obtenir_organisme(org_id))
    updated = organisme_service.mettre_a_jour_organisme(org_id, update_data)
    if not updated:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")

    # Journal d'audit pour la mise à jour réussie ; un champ légal envoyé à null (effacé) compte aussi
    audit_msg = construire_trace_audit(
        action=AuditAction.ORGANISME_UPDATE,
        actor_email=user.email,
        target=org_id,
        details={"fields_changed": champs_modifies(update_data.model_dump(exclude_unset=True), avant, updated)},
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return updated



@router.delete(
    "/{org_id}",
    response_model=dict,
    responses={409: {"description": "L'organisme est référencé par des factures (brouillons ou émises)"}},
)
async def supprimer_organisme(org_id: str, user=Depends(obtenir_superadmin_courant)):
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

    result = organisme_service.supprimer_organisme(org_id)
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Organisme non trouvé")

    # Journal d'audit pour la suppression réussie
    audit_msg = construire_trace_audit(
        action=AuditAction.ORGANISME_DELETE,
        actor_email=user.email,
        target=org_id,
        result=AuditResult.SUCCESS
    )
    logger.info(audit_msg)
    return {"message": "Organisme supprimé"}


# Endpoints de gestion des administrateurs

@router.get("/{org_id}/admins", response_model=list[AdminDisplay])
async def obtenir_admins_organisme(org_id: str, user: UserDisplay = Depends(obtenir_superadmin_courant)):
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
        admins = organisme_service.obtenir_admins_organisme(org_id)
        return admins
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{org_id}/admins", response_model=dict)
async def ajouter_admin_a_organisme(org_id: str, admin_user_id: str, user: UserDisplay = Depends(obtenir_superadmin_courant)):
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
        result = organisme_service.ajouter_admin_a_organisme(org_id, admin_user_id)

        # Journal d'audit pour l'ajout de l'administrateur
        audit_msg = construire_trace_audit(
            action=AuditAction.ORGANISME_ADMIN_ADD,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except ValueError as e:
        audit_msg = construire_trace_audit(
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
async def retirer_admin_de_organisme(org_id: str, admin_user_id: str, user: UserDisplay = Depends(obtenir_superadmin_courant)):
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
        result = organisme_service.retirer_admin_de_organisme(org_id, admin_user_id)

        # Journal d'audit pour le retrait de l'administrateur
        audit_msg = construire_trace_audit(
            action=AuditAction.ORGANISME_ADMIN_REMOVE,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except ValueError as e:
        audit_msg = construire_trace_audit(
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
async def transferer_admin_principal(org_id: str, admin_user_id: str, user: UserDisplay = Depends(obtenir_superadmin_courant)):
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
        result = organisme_service.transferer_admin_principal(org_id, admin_user_id)

        # Journal d'audit pour le transfert de l'administrateur principal
        audit_msg = construire_trace_audit(
            action=AuditAction.ORGANISME_ADMIN_PRIMARY_TRANSFER,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except ValueError as e:
        audit_msg = construire_trace_audit(
            action=AuditAction.ORGANISME_ADMIN_PRIMARY_TRANSFER,
            actor_email=user.email,
            org_id=org_id,
            target=admin_user_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise HTTPException(status_code=400, detail=str(e))
