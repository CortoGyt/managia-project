from app.api.dependencies import require_roles
from app.core.audit import AuditAction, AuditResult, build_audit_log
from app.core.logger import get_logger
from app.models.group_model import GroupCreate, GroupDisplay, GroupUpdate
from app.services.group_service import GroupService
from fastapi import APIRouter, Security

router = APIRouter()
logger = get_logger(__name__)
group_service = GroupService()


def _tracer(action, current_user, cible, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    """
    echec = erreur is not None
    message = build_audit_log(
        action=action,
        actor_email=current_user.email,
        target=cible,
        org_id=org_id,
        details=details,
        result=AuditResult.FAILURE if echec else AuditResult.SUCCESS,
        error_reason=str(erreur) if echec else None,
    )
    if echec:
        logger.warning(message)
    else:
        logger.info(message)


@router.post("/create", response_model=GroupDisplay, status_code=201)
async def create_group(
    group_data: GroupCreate,
    current_user=Security(require_roles("SuperAdmin", "Admin"))
):
    """
    Crée un nouveau groupe.

    CHAMPS REQUIS dans GroupCreate :
    - name : str - Nom du groupe (ex. : "Promo 2026 - Data Science")
    - organism_id : str - ID MongoDB de l'organisme

    Un Admin ne peut créer un groupe que dans son propre organisme (403 sinon).

    IMMUABLE : organism_id ne peut pas être modifié après la création
    """
    try:
        groupe = group_service.create_group(group_data, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_CREATE, current_user, group_data.name, group_data.organism_id, erreur=e)
        raise
    _tracer(AuditAction.GROUP_CREATE, current_user, groupe.name, groupe.organism_id)
    return groupe


@router.get("/all", response_model=list[GroupDisplay])
async def list_groups(
    organism_id: str | None = None,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère tous les groupes, avec filtrage optionnel par organisme.

    Paramètres de requête :
    - organism_id : filtre par organisme (optionnel)
    """
    return group_service.get_all_groups(organism_id=organism_id, current_user=current_user)


@router.get("/{group_id}", response_model=GroupDisplay)
async def get_group(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """Récupère un groupe par son ID"""
    return group_service.get_group(group_id, current_user=current_user)


@router.put("/{group_id}", response_model=GroupDisplay)
async def update_group(
    group_id: str,
    group_update_data: GroupUpdate,
    current_user=Security(require_roles("SuperAdmin", "Admin"))
):
    """
    Met à jour les champs du groupe (sauf le champ immuable : organism_id).

    Champs modifiables :
    - name : str - Nom du groupe
    - membres : List[str] - Liste des ID utilisateur
    """
    try:
        groupe = group_service.update_group(group_id, group_update_data, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_UPDATE, current_user, group_id, erreur=e)
        raise
    champs = ",".join(group_update_data.model_dump(exclude_unset=True))
    _tracer(AuditAction.GROUP_UPDATE, current_user, group_id, groupe.organism_id, details={"fields_changed": champs})
    return groupe


@router.delete("/{group_id}")
async def delete_group(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin"))
):
    """Supprime un groupe par son ID"""
    try:
        resultat = group_service.delete_group(group_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_DELETE, current_user, group_id, erreur=e)
        raise
    _tracer(AuditAction.GROUP_DELETE, current_user, group_id)
    return resultat


# GESTION DES MEMBRES

@router.post("/{group_id}/members/{user_id}", response_model=GroupDisplay)
async def add_member(
    group_id: str,
    user_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Ajoute un utilisateur à un groupe.

    IDEMPOTENCE : si l'utilisateur est déjà dans le groupe, renvoie l'état actuel du groupe.

    Args:
    - group_id : ID MongoDB du groupe
    - user_id : ID MongoDB de l'utilisateur
    """
    try:
        groupe = group_service.add_member(group_id, user_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_MEMBER_ADD, current_user, group_id, details={"user_id": user_id}, erreur=e)
        raise
    _tracer(AuditAction.GROUP_MEMBER_ADD, current_user, group_id, groupe.organism_id, details={"user_id": user_id})
    return groupe


@router.delete("/{group_id}/members/{user_id}", response_model=GroupDisplay)
async def remove_member(
    group_id: str,
    user_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Retire un utilisateur d'un groupe.

    IDEMPOTENCE : si l'utilisateur n'est pas dans le groupe, renvoie l'état actuel du groupe.

    Args:
    - group_id : ID MongoDB du groupe
    - user_id : ID MongoDB de l'utilisateur
    """
    try:
        groupe = group_service.remove_member(group_id, user_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_MEMBER_REMOVE, current_user, group_id, details={"user_id": user_id}, erreur=e)
        raise
    _tracer(AuditAction.GROUP_MEMBER_REMOVE, current_user, group_id, groupe.organism_id, details={"user_id": user_id})
    return groupe


@router.get("/{group_id}/members", response_model=dict)
async def get_members(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère les ID des membres d'un groupe.

    Returns:
    - group_id : str
    - membres : List[str] - ID utilisateur sous forme de chaînes
    """
    return group_service.get_members(group_id, current_user=current_user)


@router.get("/{group_id}/members/details", response_model=list)
async def list_members_with_details(
    group_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Récupère les détails des membres d'un groupe.

    Réservé à l'encadrement : un Formé n'a pas accès aux e-mails et aux rôles de ses camarades (403).

    Renvoie une liste d'objets membre avec :
    - id : str - ID MongoDB de l'utilisateur
    - email : str
    - name : str - Nom complet (prénom + nom)
    - roles : List[str] - Rôles de l'utilisateur
    """
    return group_service.list_members(group_id, current_user=current_user)
