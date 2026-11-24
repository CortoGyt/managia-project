"""
Endpoints de gestion des utilisateurs - Opérations CRUD avec contrôle d'accès selon le rôle

SuperAdmin : peut gérer (CRUD) n'importe quel utilisateur
Admin : peut gérer les utilisateurs du même organisme
Formateur : peut gérer les utilisateurs du même groupe (le groupe est une subdivision de l'organisme)
Formé : aucun accès
"""


from app.api.dependencies import exiger_roles, obtenir_utilisateur_courant
from app.core.audit import AuditAction, AuditResult, construire_trace_audit
from app.core.logger import get_logger
from app.models.users_model import UserCreate, UserDisplay, UserUpdate
from app.services.user_service import UserService
from fastapi import APIRouter, Request, Security, status
from fastapi.responses import JSONResponse

router = APIRouter()
user_service = UserService()
logger = get_logger(__name__)


def serialiser_reponse_utilisateur(user):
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


@router.get("/management/debug/count")
async def compter_utilisateurs_pour_debogage(current_user: UserDisplay = Security(exiger_roles("SuperAdmin"))):
    """Endpoint de débogage pour vérifier le nombre d'utilisateurs, réservé au SuperAdmin"""
    all_users = user_service.obtenir_tous_les_utilisateurs()
    return {"total_users": len(all_users), "message": "Consultez les logs pour un exemple de données utilisateur"}


@router.get("/management/accessible")
async def obtenir_utilisateurs_accessibles(current_user: UserDisplay = Security(obtenir_utilisateur_courant)):
    """Récupère les utilisateurs accessibles à l'utilisateur courant, avec des détails enrichis (organisme et groupes)."""
    users = user_service.obtenir_utilisateurs_accessibles_enrichis(current_user.email)
    return JSONResponse(content=serialiser_reponse_utilisateur(users))


@router.get("/management/formaturs", response_model=list[UserDisplay])
async def obtenir_formateurs(
    organism_id: str | None = None,
    current_user: UserDisplay = Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Récupère tous les utilisateurs ayant le rôle Formateur, filtré éventuellement par organism_id.

    - SuperAdmin : peut récupérer les formateurs de n'importe quel organisme (ou tous si organism_id est absent)
    - Admin : ne peut récupérer que les formateurs de son propre organisme (le paramètre organism_id est ignoré, utilise le sien)
    - Formateur : ne peut récupérer que les formateurs de son propre organisme (le paramètre organism_id est ignoré)

    Returns: liste d'objets UserDisplay avec le rôle Formateur
    """
    formaturs = user_service.obtenir_formateurs_par_organisme(current_user, organism_id)
    return JSONResponse(content=serialiser_reponse_utilisateur(formaturs))


@router.post("/management/create", status_code=status.HTTP_201_CREATED)
async def creer_utilisateur_gere_endpoint(
    user_data: UserCreate,
    request: Request,
    current_user: UserDisplay = Security(obtenir_utilisateur_courant),
):
    # Si organism_id n'est pas fourni dans le corps, utilise l'en-tête X-Organism-ID
    if not user_data.organism_id:
        org_id = request.headers.get("X-Organism-ID")
        if org_id:
            user_data.organism_id = org_id

    try:
        user = user_service.creer_utilisateur_gere(current_user.email, user_data)
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_CREATE,
            actor_email=current_user.email,
            target=user_data.email,
            org_id=user_data.organism_id,
            details={"roles": ",".join(user_data.roles)},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        content = serialiser_reponse_utilisateur(user)
        if not user_data.password:
            # Un seul token généré pour le mail et pour le lien éventuellement renvoyé à l'admin
            # (si mail désactivé, sinon `activation_path` est absent).
            content.update(user_service.envoyer_mail_activation(user_data.email))
        return JSONResponse(content=content, status_code=status.HTTP_201_CREATED)
    except Exception as e:
        # VOLONTAIRE : capture large pour garantir l'entrée du journal d'audit avant la relance ; le type et le détail de l'exception restent inchangés via un raise nu
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_CREATE,
            actor_email=current_user.email,
            target=user_data.email,
            org_id=user_data.organism_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.put("/management/update/{user_email}")
async def mettre_a_jour_utilisateur_gere_endpoint(
    user_email: str,
    user_data: UserUpdate,
    current_user: UserDisplay = Security(obtenir_utilisateur_courant),
):
    # Organisme de la cible, lu avant l'action pour la trace d'audit
    org_id = user_service.organisme_de_utilisateur(user_email)
    try:
        user = user_service.mettre_a_jour_utilisateur_gere(current_user.email, user_email, user_data)
        # Capture les champs modifiés
        updated_fields = []
        for k, v in user_data.model_dump(exclude_unset=True).items():
            if v is not None:
                updated_fields.append(k)
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            details={"fields_changed": ",".join(updated_fields)},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return JSONResponse(content=serialiser_reponse_utilisateur(user))
    except Exception as e:
        # VOLONTAIRE : capture large pour garantir l'entrée du journal d'audit avant la relance ; le type et le détail de l'exception restent inchangés via un raise nu
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.delete("/management/delete/{user_email}", response_model=dict)
async def supprimer_utilisateur_gere_endpoint(
    user_email: str,
    current_user: UserDisplay = Security(obtenir_utilisateur_courant),
):
    # Organisme de la cible, lu avant l'action pour la trace d'audit
    org_id = user_service.organisme_de_utilisateur(user_email)
    try:
        result = user_service.supprimer_utilisateur_gere(current_user.email, user_email)
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_DELETE,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except Exception as e:
        # VOLONTAIRE : capture large pour garantir l'entrée du journal d'audit avant la relance ; le type et le détail de l'exception restent inchangés via un raise nu
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_DELETE,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.post("/management/set_inactive/{user_email}", response_model=dict)
async def desactiver_utilisateur_gere_endpoint(
    user_email: str,
    current_user: UserDisplay = Security(obtenir_utilisateur_courant),
):
    # Organisme de la cible, lu avant l'action pour la trace d'audit
    org_id = user_service.organisme_de_utilisateur(user_email)
    try:
        result = user_service.desactiver_utilisateur_gere(current_user.email, user_email)
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            details={"field_changed": "is_active", "new_value": False},
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except Exception as e:
        # VOLONTAIRE : capture large pour garantir l'entrée du journal d'audit avant la relance ; le type et le détail de l'exception restent inchangés via un raise nu
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_UPDATE,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            details={"field_changed": "is_active"},
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise


@router.get("/management/user/{user_email}")
async def obtenir_utilisateur_gere_endpoint(
    user_email: str,
    current_user: UserDisplay = Security(obtenir_utilisateur_courant),
):
    user = user_service.obtenir_utilisateur_gere(current_user.email, user_email)
    return JSONResponse(content=serialiser_reponse_utilisateur(user))


@router.post("/management/send-password-reset/{user_email}", response_model=dict)
async def envoyer_mail_reinitialisation_mot_de_passe(
    user_email: str,
    current_user: UserDisplay = Security(obtenir_utilisateur_courant),
):
    # Organisme de la cible, lu avant l'action pour la trace d'audit
    org_id = user_service.organisme_de_utilisateur(user_email)
    try:
        result = user_service.envoyer_reinitialisation_mot_de_passe_gere(current_user.email, user_email)
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_PASSWORD_RESET,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            result=AuditResult.SUCCESS
        )
        logger.info(audit_msg)
        return result
    except Exception as e:
        # VOLONTAIRE : capture large pour garantir l'entrée du journal d'audit avant la relance ; le type et le détail de l'exception restent inchangés via un raise nu
        audit_msg = construire_trace_audit(
            action=AuditAction.USER_PASSWORD_RESET,
            actor_email=current_user.email,
            target=user_email,
            org_id=org_id,
            result=AuditResult.FAILURE,
            error_reason=str(e)
        )
        logger.warning(audit_msg)
        raise
