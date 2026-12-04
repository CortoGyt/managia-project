from app.api.dependencies import exiger_roles
from app.core.audit import (
    AuditAction,
    champs_modifies,
    cible_avec_nom,
    lire_etat_avant,
    tracer_audit,
)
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
    tracer_audit(logger, action, current_user.email, cible, org_id, details, erreur)


@router.post("/create", response_model=GroupDisplay, status_code=201)
async def creer_groupe(
    group_data: GroupCreate,
    current_user=Security(exiger_roles("SuperAdmin", "Admin"))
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
        groupe = group_service.creer_groupe(group_data, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_CREATE, current_user, group_data.name, group_data.organism_id, erreur=e)
        raise
    _tracer(AuditAction.GROUP_CREATE, current_user, groupe.name, groupe.organism_id)
    return groupe


@router.get("/all", response_model=list[GroupDisplay])
async def lister_groupes(
    organism_id: str | None = None,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère tous les groupes, avec filtrage optionnel par organisme.

    Paramètres de requête :
    - organism_id : filtre par organisme (optionnel)
    """
    return group_service.obtenir_tous_les_groupes(organism_id=organism_id, current_user=current_user)


@router.get("/{group_id}", response_model=GroupDisplay)
async def obtenir_groupe(
    group_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """Récupère un groupe par son ID"""
    return group_service.obtenir_groupe(group_id, current_user=current_user)


@router.put("/{group_id}", response_model=GroupDisplay)
async def mettre_a_jour_groupe(
    group_id: str,
    group_update_data: GroupUpdate,
    current_user=Security(exiger_roles("SuperAdmin", "Admin"))
):
    """
    Met à jour les champs du groupe (sauf le champ immuable : organism_id).

    Champs modifiables :
    - name : str - Nom du groupe
    - membres : List[str] - Liste des ID utilisateur
    """
    avant = lire_etat_avant(lambda: group_service.obtenir_groupe(group_id, current_user=current_user))
    try:
        groupe = group_service.mettre_a_jour_groupe(group_id, group_update_data, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_UPDATE, current_user, group_id, erreur=e)
        raise
    champs = champs_modifies(group_update_data.model_dump(exclude_unset=True), avant, groupe)
    _tracer(AuditAction.GROUP_UPDATE, current_user, group_id, groupe.organism_id, details={"fields_changed": champs})
    return groupe


@router.delete("/{group_id}")
async def supprimer_groupe(
    group_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin"))
):
    """Supprime un groupe par son ID"""
    nom, org_id = group_service.resume_pour_audit(group_id)
    cible = cible_avec_nom(nom, group_id)
    try:
        resultat = group_service.supprimer_groupe(group_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_DELETE, current_user, cible, org_id, erreur=e)
        raise
    _tracer(AuditAction.GROUP_DELETE, current_user, cible, org_id)
    return resultat


# GESTION DES MEMBRES

@router.post("/{group_id}/members/{user_id}", response_model=GroupDisplay)
async def ajouter_membre(
    group_id: str,
    user_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Ajoute un utilisateur à un groupe.

    IDEMPOTENCE : si l'utilisateur est déjà dans le groupe, renvoie l'état actuel du groupe.

    Args:
    - group_id : ID MongoDB du groupe
    - user_id : ID MongoDB de l'utilisateur
    """
    try:
        groupe = group_service.ajouter_membre(group_id, user_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_MEMBER_ADD, current_user, group_id, details={"user_id": user_id}, erreur=e)
        raise
    _tracer(AuditAction.GROUP_MEMBER_ADD, current_user, group_id, groupe.organism_id, details={"user_id": user_id})
    return groupe


@router.delete("/{group_id}/members/{user_id}", response_model=GroupDisplay)
async def retirer_membre(
    group_id: str,
    user_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Retire un utilisateur d'un groupe.

    IDEMPOTENCE : si l'utilisateur n'est pas dans le groupe, renvoie l'état actuel du groupe.

    Args:
    - group_id : ID MongoDB du groupe
    - user_id : ID MongoDB de l'utilisateur
    """
    try:
        groupe = group_service.retirer_membre(group_id, user_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.GROUP_MEMBER_REMOVE, current_user, group_id, details={"user_id": user_id}, erreur=e)
        raise
    _tracer(AuditAction.GROUP_MEMBER_REMOVE, current_user, group_id, groupe.organism_id, details={"user_id": user_id})
    return groupe


@router.get("/{group_id}/members", response_model=dict)
async def obtenir_membres(
    group_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère les ID des membres d'un groupe.

    Returns:
    - group_id : str
    - membres : List[str] - ID utilisateur sous forme de chaînes
    """
    return group_service.obtenir_membres(group_id, current_user=current_user)


@router.get("/{group_id}/members/details", response_model=list)
async def lister_membres_avec_details(
    group_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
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
    return group_service.lister_membres(group_id, current_user=current_user)
