from app.api.dependencies import exiger_roles
from app.core.audit import (
    AuditAction,
    cible_avec_nom,
    details_de_modification,
    tracer_audit,
)
from app.core.logger import get_logger
from app.models.session_model import SessionDisplay
from app.models.session_template_model import (
    CloneSessionTemplateRequest,
    SessionTemplateCreate,
    SessionTemplateDisplay,
    SessionTemplateUpdate,
)
from app.services.session_template_service import SessionTemplateService
from fastapi import APIRouter, Security

router = APIRouter()
template_service = SessionTemplateService()


logger = get_logger(__name__)


def _tracer(action, current_user, cible, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    """
    tracer_audit(logger, action, current_user.email, cible, org_id, details, erreur)


@router.post("/create", response_model=SessionTemplateDisplay, status_code=201)
async def creer_template(
    template_data: SessionTemplateCreate,
    current_user=Security(exiger_roles("SuperAdmin", "Admin")),
):
    """
    Crée un nouveau template de session.

    CHAMPS REQUIS dans SessionTemplateCreate :
    - name : str (unique par organisme)
    - template_type : "video_course" ou "text_course"
    - default_duration : int (minutes, doit être > 0)
    - organization_id : str (ID MongoDB de l'organisme)

    OPTIONNEL :
    - description : str
    - model_allocation : List[str] (ID de modèles IA)

    CHAMPS IMMUABLES (après création) :
    - name
    - template_type
    - organization_id

    CONTRÔLE D'ACCÈS :
    - SuperAdmin : peut créer des templates dans n'importe quel organisme
    - Admin : ne peut créer des templates que dans son propre organisme (organization_id imposé)

    Returns:
        SessionTemplateDisplay avec l'ID du template créé
    """
    try:
        template = template_service.creer_template(template_data, current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_TEMPLATE_CREATE, current_user, template_data.name, template_data.organization_id, erreur=e)
        raise
    _tracer(
        AuditAction.SESSION_TEMPLATE_CREATE,
        current_user,
        cible_avec_nom(template.name, template.id),
        template.organization_id,
        details={"template_type": template.template_type.value},
    )
    return template


@router.get("/", response_model=list[SessionTemplateDisplay])
async def lister_templates(
    org_id: str | None = None,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur")),
):
    """
    Liste tous les templates de session d'un organisme.

    PARAMÈTRES DE REQUÊTE :
    - org_id : ID d'organisme optionnel pour filtrer

    CONTRÔLE D'ACCÈS :
    - SuperAdmin : peut lister les templates de n'importe quel organisme (ou tous si org_id est absent)
    - Admin/Formateur : ne peut lister que les templates de son propre organisme (le paramètre org_id est ignoré)

    Returns:
        Liste d'objets SessionTemplateDisplay
    """
    return template_service.obtenir_tous_les_templates(current_user, org_id)


@router.get("/{template_id}", response_model=SessionTemplateDisplay)
async def obtenir_template(
    template_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur")),
):
    """
    Récupère un template de session par son ID.

    CONTRÔLE D'ACCÈS :
    - SuperAdmin : peut accéder à n'importe quel template
    - Admin/Formateur : ne peut accéder qu'aux templates de son propre organisme

    Args:
        template_id: ID MongoDB du template

    Returns:
        SessionTemplateDisplay

    Raises:
        HTTPException 404: template introuvable
        HTTPException 403: non autorisé à accéder à ce template
    """
    return template_service.obtenir_template(template_id, current_user)


@router.put("/{template_id}", response_model=SessionTemplateDisplay)
async def mettre_a_jour_template(
    template_id: str,
    template_data: SessionTemplateUpdate,
    current_user=Security(exiger_roles("SuperAdmin", "Admin")),
):
    """
    Met à jour un template de session (mise à jour partielle).

    CHAMPS IMMUABLES (non modifiables) :
    - name
    - template_type
    - organization_id

    CHAMPS MODIFIABLES :
    - description
    - model_allocation
    - default_duration

    CONTRÔLE D'ACCÈS :
    - SuperAdmin : peut mettre à jour n'importe quel template
    - Admin : ne peut mettre à jour que les templates de son propre organisme

    Args:
        template_id: ID MongoDB du template
        template_data: SessionTemplateUpdate

    Returns:
        SessionTemplateDisplay mis à jour

    Raises:
        HTTPException 404: template introuvable
        HTTPException 403: non autorisé à mettre à jour ce template
    """
    details = details_de_modification(template_data, {"default_duration", "model_allocation"})
    try:
        template = template_service.mettre_a_jour_template(template_id, template_data, current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_TEMPLATE_UPDATE, current_user, template_id, details=details, erreur=e)
        raise
    _tracer(
        AuditAction.SESSION_TEMPLATE_UPDATE,
        current_user,
        cible_avec_nom(template.name, template_id),
        template.organization_id,
        details=details,
    )
    return template


@router.delete("/{template_id}")
async def supprimer_template(
    template_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin")),
):
    """
    Supprime un template de session.

    CONTRÔLE D'ACCÈS :
    - SuperAdmin : peut supprimer n'importe quel template
    - Admin : ne peut supprimer que les templates de son propre organisme

    Args:
        template_id: ID MongoDB du template

    Returns:
        dict avec le message de suppression

    Raises:
        HTTPException 404: template introuvable
        HTTPException 403: non autorisé à supprimer ce template
    """
    nom, org_id = template_service.resume_pour_audit(template_id)
    cible = cible_avec_nom(nom, template_id)
    try:
        resultat = template_service.supprimer_template(template_id, current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_TEMPLATE_DELETE, current_user, cible, org_id, erreur=e)
        raise
    _tracer(AuditAction.SESSION_TEMPLATE_DELETE, current_user, cible, org_id)
    return resultat


@router.post("/{template_id}/clone", response_model=SessionDisplay, status_code=201)
async def cloner_template_vers_session(
    template_id: str,
    clone_request: CloneSessionTemplateRequest,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur")),
):
    """
    Clone un SessionTemplate en une véritable instance de Session.

    Cela crée une nouvelle Session avec :
    - Les champs propres à l'instance (group_id, formateur_id, start_time, end_time) issus de la requête
    - Les champs du template (model_allocation, contexte template_type) issus du template
    - source_template_id défini pour la traçabilité

    CHAMPS REQUIS dans CloneSessionTemplateRequest :
    - template_id : issu du chemin de l'URL
    - group_id : str (ID MongoDB du groupe)
    - formateur_id : str (ID utilisateur MongoDB, doit avoir le rôle Formateur)
    - start_time : datetime (format ISO)

    CHAMPS OPTIONNELS dans CloneSessionTemplateRequest :
    - end_time : datetime ; si None, dérivé comme start_time + template.default_duration
    - session_name : str ; si None, utilise template.name
    - description : str ; si None, utilise template.description

    VALIDATION (déléguée à creer_session) :
    - formateur_id doit exister et avoir le rôle Formateur
    - group_id doit exister
    - end_time doit être > start_time
    - session_name + formateur_id + group_id doit être unique (empêche les doublons)

    CONTRÔLE D'ACCÈS :
    - L'utilisateur ne peut cloner que les templates qu'il peut voir (globaux ou privés de son organisme)
    - La session clonée est créée dans l'organisme de l'utilisateur

    Returns:
        SessionDisplay (session nouvellement créée avec source_template_id)

    Raises:
        HTTPException 404: template introuvable ou non visible pour l'utilisateur
        HTTPException 403: non autorisé à accéder à ce template
        HTTPException 400: requête de clonage invalide (groupe/formateur invalide, etc.)
    """
    try:
        session = template_service.cloner_template_dans_session(template_id, clone_request, current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_TEMPLATE_CLONE, current_user, template_id, erreur=e)
        raise
    _tracer(
        AuditAction.SESSION_TEMPLATE_CLONE,
        current_user,
        template_id,
        session.organization_id,
        details={"session_id": session.id, "session_name": session.session_name, "group_id": session.group_id},
    )
    return session
