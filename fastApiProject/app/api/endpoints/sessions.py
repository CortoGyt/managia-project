from datetime import datetime, timezone
from typing import Any

from app.api.dependencies import exiger_roles, obtenir_utilisateur_courant
from app.connector.connectorBDD import MongoAccess
from app.core.audit import (
    AuditAction,
    cible_avec_nom,
    details_de_modification,
    tracer_audit,
)
from app.core.logger import get_logger
from app.models.session_model import SessionCreate, SessionDisplay, SessionUpdate
from app.services.model_rights_resolver import resoudre_droits_modeles
from app.services.model_service import ModelService
from app.services.session_service import SessionService
from fastapi import APIRouter, HTTPException, Query, Security, status

logger = get_logger(__name__)


def grouper_modeles_par_type(enriched_models: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """
    Fonction pure : regroupe les modèles par type, en omettant les types vides.

    Args:
        enriched_models: Liste de dicts, chacun avec les clés :
            - model_id (str)
            - type (str : 'text', 'image' ou 'video')
            - display_name (str)
            - (tout autre champ transmis inchangé)

    Returns:
        Dict associant chaque type à sa liste de modèles. Exemple :
            {
                "text": [
                    {"model_id": "gpt-4o-mini", "display_name": "GPT-4o Mini"},
                    {"model_id": "mistral-small", "display_name": "Mistral Small"}
                ],
                "video": [
                    {"model_id": "amazon-nova-reel-1-0", "display_name": "Amazon Nova Reel 1.0"}
                ]
            }

        Les types vides sont omis (ex. : sans modèle d'image, la clé "image" est absente).
        Si enriched_models est vide, renvoie {} (dict vide, pas None).
    """
    grouped = {}
    for model in enriched_models:
        model_type = model.get("type", "text")
        if model_type not in grouped:
            grouped[model_type] = []
        grouped[model_type].append(model)
    return grouped


router = APIRouter()
session_service = SessionService()


def _tracer(action, current_user, cible, org_id=None, details=None, erreur=None):
    """
    Écrit une ligne d'audit : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Les routes l'appellent aussi sur échec (capture large volontaire, suivie d'un `raise` nu) pour
    que la tentative laisse une trace ; le type et le détail de l'exception restent inchangés.
    """
    tracer_audit(logger, action, current_user.email, cible, org_id, details, erreur)


@router.post("/create_session", response_model=SessionDisplay, status_code=201)
async def creer_session(
    session_data: SessionCreate,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Crée une nouvelle session.

    CHAMPS REQUIS dans SessionCreate :
    - session_name : str
    - start_time : datetime (format ISO)
    - end_time : datetime (format ISO, doit être > start_time)
    - formateur_id : str (ID utilisateur MongoDB, doit avoir le rôle Formateur)
    - group_id : str (ID MongoDB liant à group_db)
    - organization_id : str

    OPTIONNEL :
    - description : str
    - status : "En cours" ou "Terminé" (par défaut "En cours")
    - formateur_name : str (IGNORÉ - le serveur le dérive de l'enregistrement utilisateur formateur_id)

    CHAMPS IMMUABLES (après création) :
    - session_name, group_id, formateur_id, formateur_name, organization_id, start_time, end_time

    PORTÉE PAR ORGANISME :
    - SuperAdmin : peut créer dans n'importe quel organisme
    - Admin : ne peut créer QUE dans son propre organisme (organism_id)
    - Formateur : NON AUTORISÉ (utiliser POST /session-templates/{template_id}/clone à la place)

    Note : les participants sont dérivés de group_id.membres, pas d'un fichier téléversé.
    Utiliser l'endpoint d'import CSV pour ajouter des utilisateurs à un groupe avant de créer des sessions.

    Validation :
    - end_time doit être strictement > start_time (vérifié au niveau Pydantic et au niveau du service)
    - formateur_id doit référencer un utilisateur existant avec le rôle Formateur dans le même organisme
    """
    try:
        session = session_service.creer_session(session_data, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_CREATE, current_user, session_data.session_name, session_data.organization_id, erreur=e)
        raise
    _tracer(
        AuditAction.SESSION_CREATE,
        current_user,
        cible_avec_nom(session.session_name, session.id),
        session.organization_id,
        details={"group_id": session.group_id},
    )
    return session


@router.get("/all_session/", response_model=list[SessionDisplay])
async def lire_toutes_les_sessions(
    group_id: str | None = None,
    status: str | None = None,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère toutes les sessions, avec filtrage optionnel et visibilité selon le rôle.

    Visibilité selon le rôle :
    - SuperAdmin : voit toutes les sessions
    - Admin : ne voit que les sessions de son organization_id
    - Formateur : ne voit que ses propres sessions assignées (formateur_id == current_user.id)
    - Formé : ne voit que les sessions des groupes dont il est membre (group.membres)

    Paramètres de requête (appliqués après le filtrage de visibilité) :
    - group_id : filtre par groupe (optionnel)
    - status : filtre par statut "En cours" ou "Terminé" (optionnel)
    """
    return session_service.obtenir_toutes_les_sessions(current_user, group_id=group_id, status=status)


@router.get("/get/{session_id}", response_model=SessionDisplay)
async def obtenir_session(
    session_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur", "Formé"))
):
    """
    Récupère une session par son ID, avec vérification de visibilité selon le rôle.

    Visibilité selon le rôle :
    - SuperAdmin : peut récupérer n'importe quelle session
    - Admin : ne peut récupérer que les sessions de son organization_id
    - Formateur : ne peut récupérer que ses propres sessions assignées
    - Formé : ne peut récupérer que les sessions des groupes dont il est membre

    Renvoie 404 si la session n'existe pas OU n'est pas visible pour current_user.
    (Pas de 403, pour éviter toute fuite d'information.)
    """
    return session_service.obtenir_session(current_user, session_id)


@router.put("/update/{session_id}", response_model=SessionDisplay)
async def mettre_a_jour_session(
    session_id: str,
    session_update_data: SessionUpdate,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Met à jour les champs de la session (sauf les champs immuables : session_name, group_id, formateur_name, organization_id).

    Champs modifiables :
    - description : str
    - start_time : datetime
    - end_time : datetime
    - status : "En cours" ou "Terminé"

    PORTÉE PAR ORGANISME :
    - SuperAdmin : peut mettre à jour n'importe quelle session
    - Admin : ne peut mettre à jour QUE les sessions de son propre organisme
    - Formateur : ne peut mettre à jour QUE ses propres sessions (formateur_id == current_user.id)
    """
    details = details_de_modification(session_update_data, {"start_time", "end_time", "status"})
    try:
        session = session_service.mettre_a_jour_session(session_id, session_update_data, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_UPDATE, current_user, session_id, details=details, erreur=e)
        raise
    _tracer(
        AuditAction.SESSION_UPDATE,
        current_user,
        cible_avec_nom(session.session_name, session_id),
        session.organization_id,
        details=details,
    )
    return session


@router.delete("/delete/{session_id}")
async def supprimer_session(
    session_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """
    Supprime une session par son ID.

    PORTÉE PAR ORGANISME :
    - SuperAdmin : peut supprimer n'importe quelle session
    - Admin : ne peut supprimer QUE les sessions de son propre organisme
    - Formateur : ne peut supprimer QUE ses propres sessions (formateur_id == current_user.id)
    """
    nom, org_id = session_service.resume_pour_audit(session_id)
    cible = cible_avec_nom(nom, session_id)
    try:
        resultat = session_service.supprimer_session(session_id, current_user=current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_DELETE, current_user, cible, org_id, erreur=e)
        raise
    _tracer(AuditAction.SESSION_DELETE, current_user, cible, org_id)
    return resultat


@router.post("/mark_complete/{session_id}", response_model=SessionDisplay)
async def marquer_session_terminee(
    session_id: str,
    current_user=Security(exiger_roles("SuperAdmin", "Admin", "Formateur"))
):
    """Marque une session comme terminée (status = 'Terminé')"""
    try:
        session = session_service.marquer_session_terminee(session_id, current_user)
    except Exception as e:
        _tracer(AuditAction.SESSION_COMPLETE, current_user, session_id, erreur=e)
        raise
    _tracer(AuditAction.SESSION_COMPLETE, current_user, cible_avec_nom(session.session_name, session_id), session.organization_id)
    return session


@router.get("/available-models", tags=["model-rights"])
async def obtenir_modeles_disponibles(
    timestamp: str = Query(None, description="Query timestamp (ISO format). Defaults to current time."),
    current_user=Security(obtenir_utilisateur_courant)
) -> dict[str, list[dict[str, Any]]]:
    """
    Résout les modèles IA disponibles pour l'utilisateur authentifié à un horodatage donné, groupés par type.

    Déroulement :
    1. Analyse l'horodatage (par défaut, l'heure actuelle)
    2. Appelle resoudre_droits_modeles() pour l'utilisateur courant afin d'obtenir un Set[str] de model_ids accessibles
    3. Interroge par lot models_config_db pour obtenir {model_id, type, display_name} de chacun
    4. Appelle grouper_modeles_par_type() pour organiser en structure indexée par type
    5. Renvoie le dict groupé, les types vides étant omis

    Paramètres de requête :
    - timestamp (optionnel) : datetime ISO-8601. Par défaut, l'heure actuelle.

    Returns:
    - Dict avec des clés de type ("text", "image", "video"), chacune associée à une liste
      d'objets {model_id, display_name}. Les types vides sont omis.
      Si aucun modèle n'est résolu, renvoie un dict vide {}.
      Exemple de réponse :
      {
        "text": [
          {"model_id": "gpt-4o-mini", "display_name": "GPT-4o Mini"},
          {"model_id": "mistral-small", "display_name": "Mistral Small"}
        ],
        "video": [
          {"model_id": "amazon-nova-reel-1-0", "display_name": "Amazon Nova Reel 1.0"}
        ]
      }

    Auth :
    - Utilisateur authentifié requis (current_user est obligatoire)
    - Renvoie uniquement les modèles accessibles à l'utilisateur appelant (non interrogeable pour d'autres utilisateurs)

    Raises:
    - HTTPException 400 si le format de l'horodatage est invalide
    - HTTPException 500 si la requête en base échoue
    """
    try:
        # Analyse l'horodatage s'il est fourni, sinon utilise l'heure actuelle
        if timestamp:
            # Gère le format ISO avec ou sans information de fuseau horaire
            try:
                ts = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            except ValueError:
                ts = datetime.fromisoformat(timestamp)
        else:
            ts = datetime.now(timezone.utc)

        # Récupère la base MongoDB depuis le connecteur
        mongo = MongoAccess()
        db = mongo.db

        # Résout les droits sur les modèles pour l'utilisateur courant
        user_id = str(current_user.id)
        model_ids = resoudre_droits_modeles(
            user_id=user_id,
            timestamp=ts,
            db_client=db,
            user_roles=current_user.roles,
            user_org_id=str(current_user.organism_id) if current_user.organism_id else None
        )

        # Sortie anticipée si aucun modèle
        if not model_ids:
            return {}

        # Récupère tous les modèles actifs, type/display_name complétés depuis FALLBACK_MODELS
        model_service = ModelService()
        all_active_models = model_service.obtenir_modeles_actifs()

        # Filtre sur ceux présents dans model_ids, et valide le type avec journalisation
        enriched_models = []
        for model in all_active_models:
            if model.get("model_id") in model_ids:
                model_type = model.get("type")

                # Journalise un avertissement si le type est manquant ou inattendu
                if not model_type or model_type not in ("text", "image", "video"):
                    logger.warning(
                        f"Modèle {model.get('model_id')} : champ type manquant ou invalide "
                        f"(reçu {model_type!r}), repli sur 'text'"
                    )
                    model_type = "text"

                enriched_models.append({
                    "model_id": model.get("model_id"),
                    "type": model_type,
                    "display_name": model.get("display_name", model.get("model_id"))
                })

        # Regroupe et renvoie
        return grouper_modeles_par_type(enriched_models)

    except Exception:
        logger.exception("Erreur lors de la résolution des modèles disponibles")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de la résolution des modèles disponibles"
        )
