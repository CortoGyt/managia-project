from app.api.dependencies import require_roles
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


@router.post("/create", response_model=SessionTemplateDisplay, status_code=201)
async def creer_template(
    template_data: SessionTemplateCreate,
    current_user=Security(require_roles("SuperAdmin", "Admin")),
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
    return template_service.creer_template(template_data, current_user)


@router.get("/", response_model=list[SessionTemplateDisplay])
async def list_templates(
    org_id: str | None = None,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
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
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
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
    current_user=Security(require_roles("SuperAdmin", "Admin")),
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
    return template_service.mettre_a_jour_template(template_id, template_data, current_user)


@router.delete("/{template_id}")
async def supprimer_template(
    template_id: str,
    current_user=Security(require_roles("SuperAdmin", "Admin")),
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
    return template_service.supprimer_template(template_id, current_user)


@router.post("/{template_id}/clone", response_model=SessionDisplay, status_code=201)
async def clone_template_to_session(
    template_id: str,
    clone_request: CloneSessionTemplateRequest,
    current_user=Security(require_roles("SuperAdmin", "Admin", "Formateur")),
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
    return template_service.cloner_template_dans_session(template_id, clone_request, current_user)
