from datetime import datetime, timezone

from app.connector.connectorBDD import MongoAccess
from app.core.config import load_model_config, settings
from app.core.exceptions import ResourceNotFoundException
from app.core.logger import get_logger
from app.core.security import empreinte_mot_de_passe
from app.crud.users_crud import UserCRUD
from app.models.token import TokenData
from app.models.users_model import UserDisplay
from app.services.budget_service import BudgetService, micro_euros_vers_euros
from app.services.model_rights_resolver import resolve_model_rights
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import ValidationError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token", auto_error=False)

user_crud = UserCRUD()
logger = get_logger(__name__)


def get_user_roles_from_email(email: str) -> list[str]:
    """
    Récupère les rôles d'un utilisateur à partir de son email uniquement. Utilisé par le
    middleware pour vérifier le statut SuperAdmin. Renvoie une liste vide si introuvable.
    """
    try:
        user = user_crud.get_user_by_email(email=email)
        if user:
            return user.get("roles", [])
    except ResourceNotFoundException:
        # Cas attendu : utilisateur introuvable (pas une erreur, simple recherche)
        logger.debug(f"Utilisateur introuvable lors de la recherche par email : {email}")
        return []
    except Exception:
        # VOLONTAIRE : capture large pour la robustesse de la dépendance
        # Gère proprement les erreurs inattendues (base indisponible, problèmes réseau, etc.)
        logger.exception(f"Erreur inattendue lors de la récupération des rôles pour {email}")
        return []


def extract_token_from_request(
    request: Request,
    token_from_header: str | None = Depends(oauth2_scheme)
) -> str:
    """
    Extrait le jeton JWT depuis l'une des sources suivantes :
    1. En-tête Authorization (jeton Bearer) - pour la compatibilité ascendante
    2. Cookie HttpOnly (access_token) - méthode recommandée

    Priorité : Cookie > En-tête

    Args:
        request: Objet requête FastAPI
        token_from_header: Jeton depuis l'en-tête Authorization (s'il est présent)

    Returns:
        str: Le jeton JWT

    Raises:
        HTTPException: Si aucun jeton n'est trouvé dans l'une ou l'autre source
    """
    # [OK] Priorité 1 : vérifie le cookie HttpOnly (le plus sûr)
    token_from_cookie = request.cookies.get("access_token")
    if token_from_cookie:
        logger.debug("Jeton extrait du cookie HttpOnly")
        return token_from_cookie

    # [OK] Priorité 2 : vérifie l'en-tête Authorization (pour la compatibilité ascendante)
    if token_from_header:
        logger.debug("Jeton extrait de l'en-tête Authorization")
        return token_from_header

    # Aucun jeton trouvé
    logger.warning("Aucun jeton d'authentification trouvé dans le cookie ou l'en-tête")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Aucun identifiant d'authentification fourni",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    request: Request,
    token_from_header: str | None = Depends(oauth2_scheme)
):
    """
    Récupère l'utilisateur actuel à partir du token JWT.

    Supports both:
    - HttpOnly cookie (access_token) - recommended
    - Authorization header (Bearer token) - backward compatibility

    Args:
        request (Request): FastAPI request object (for cookie access)
        token_from_header (Optional[str]): Token from header (if present)

    Returns:
        UserDisplay: L'utilisateur actuel.

    Raises:
        HTTPException: Si les informations du token ne sont pas valides.

    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Impossible de valider les identifiants",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Extrait le jeton du cookie ou de l'en-tête
        token = extract_token_from_request(request, token_from_header)
    except HTTPException:
        raise credentials_exception

    try:
        payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            logger.warning("Jeton sans la revendication 'sub'")
            raise credentials_exception
        if "session_name" in payload:
            logger.warning("Jeton d'activation ou de réinitialisation refusé comme jeton de connexion")
            raise credentials_exception
        token_data = TokenData(email=username)
    except JWTError as e:
        logger.warning(f"Jeton JWT invalide : {str(e)[:50]}")  # Tronqué pour la journalisation
        raise credentials_exception

    user = user_crud.get_user_by_email(email=token_data.email)
    if user is None:
        logger.warning(f"Utilisateur introuvable pour le jeton : {token_data.email}")
        raise credentials_exception

    # Jeton lié au mot de passe : refusé si le mot de passe a changé depuis la connexion
    if "pwd" in payload and payload["pwd"] != empreinte_mot_de_passe(user.get("hashed_password") or ""):
        logger.warning(f"Jeton refusé : le mot de passe a changé depuis la connexion ({token_data.email})")
        raise credentials_exception

    logger.debug("[get_current_user] Utilisateur brut depuis la base :")
    logger.debug(f"  - email: {user.get('email')}")
    logger.debug(f"  - _id: {user.get('_id')} (type: {type(user.get('_id')).__name__})")
    logger.debug(f"  - organism_id: {user.get('organism_id')} (type: {type(user.get('organism_id')).__name__})")
    logger.debug(f"  - roles: {user.get('roles')}")

    # Convertit les champs ObjectId en chaînes pour la validation Pydantic
    if "_id" in user:
        user["_id"] = str(user["_id"])
    if user.get("organism_id"):
        user["organism_id"] = str(user["organism_id"])

    # Retire group_id s'il est présent (refonte phase 1 : les utilisateurs n'ont plus de group_id direct)
    # Les utilisateurs appartiennent à des groupes via la relation group_db.membres
    if "group_id" in user:
        del user["group_id"]

    logger.debug("[get_current_user] Après nettoyage :")
    logger.debug(f"  - _id: {user.get('_id')} (type: {type(user.get('_id')).__name__})")
    logger.debug(f"  - organism_id: {user.get('organism_id')} (type: {type(user.get('organism_id')).__name__})")

    try:
        result = UserDisplay(**user)
        logger.debug("[OK] UserDisplay créé avec succès :")
        logger.debug(f"  - email: {result.email}")
        logger.debug(f"  - organism_id: {result.organism_id}")
        return result
    except (ValidationError, TypeError) as e:
        logger.error(f"Erreur lors de la création de UserDisplay depuis l'utilisateur en base : {e}")
        logger.debug(f"Données utilisateur : {user}")
        raise credentials_exception


def check_user_role(current_user: UserDisplay, required_roles: list[str]):
    """
    Vérifie si l'utilisateur actuel possède un des rôles requis.

    Args:
        current_user (UserDisplay): L'utilisateur actuellement authentifié.
        required_roles (List[str]): La liste des rôles requis pour accéder à la ressource.

    Raises:
        HTTPException: Si l'utilisateur n'a pas le rôle requis.
    """
    has_role = False
    for role in required_roles:
        if role in current_user.roles:
            has_role = True
            break
    if not has_role:
        raise HTTPException(status_code=403, detail="Accès refusé : permissions insuffisantes")


def ensure_org_access(org_id: str, current_user: UserDisplay) -> None:
    """
    Vérifie qu'un Admin/Formateur/Formé n'accède qu'aux données de son propre organisme.
    Un SuperAdmin n'a aucune restriction.

    Utilisée par les endpoints /preferences et /reglages/organismes (auparavant dupliquée
    mot pour mot dans ces deux fichiers sous deux noms différents, constat M2 de l'audit
    du 29/10/2026).

    Args:
        org_id: ID de l'organisme demandé
        current_user: Utilisateur authentifié

    Raises:
        HTTPException: 403 si l'utilisateur n'a pas accès à cet organisme
    """
    if "SuperAdmin" in current_user.roles:
        return
    if getattr(current_user, "organism_id", None) != org_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Accès refusé pour cet organisme")


def get_current_superadmin(current_user: UserDisplay = Depends(get_current_user)):
    """
    Vérifie que l'utilisateur est superadmin.
    """
    check_user_role(current_user, required_roles=["SuperAdmin"])
    return current_user


def require_roles(*roles: str):
    """
    Fabrique qui renvoie une dépendance FastAPI imposant un accès selon le rôle.

    Usage :
        current_user: UserDisplay = Security(require_roles("SuperAdmin", "Admin"))

    Args:
        *roles: Un ou plusieurs noms de rôle. L'utilisateur authentifié doit en avoir au moins un.

    Returns:
        Une dépendance appelable qui renvoie le UserDisplay authentifié, ou lève une erreur 403.
    """
    async def role_checker(current_user: UserDisplay = Depends(get_current_user)) -> UserDisplay:
        has_role = False
        for role in roles:
            if role in current_user.roles:
                has_role = True
                break
        if not has_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Accès refusé : permissions insuffisantes",
            )
        return current_user

    # Donne à chaque fermeture un __name__ unique pour que le cache de dépendances de FastAPI
    # traite require_roles("Admin") et require_roles("SuperAdmin") comme distincts.
    role_checker.__name__ = f"require_roles_{'_'.join(roles)}"
    return role_checker


def validate_model_allowed(request: Request, model_id: str) -> None:
    """
    Vérifie que le modèle demandé figure dans la liste des modèles autorisés de l'organisme
    et qu'il n'est pas désactivé.

    Args:
        request (Request): Objet requête FastAPI avec state.allowed_models
        model_id (str): L'ID du modèle à valider

    Raises:
        HTTPException: 403 si le modèle n'est pas dans allowed_models ou s'il est désactivé
    """

    logger.debug(f"[validate_model_allowed] Validation du modèle : {model_id}")

    allowed_models = getattr(request.state, "allowed_models", None)
    org_id = getattr(request.state, "org_id", None)

    logger.debug(f"  - org_id depuis request.state : {org_id}")
    logger.debug(f"  - allowed_models depuis le middleware : {allowed_models}")

    # Si le middleware n'a pas défini allowed_models, utilise les valeurs par défaut de la config ou de la base
    if allowed_models is None:
        logger.warning("[ERREUR] Aucun allowed_models dans request.state, tentative de repli")
        try:
            logger.debug("Tentative de chargement des modèles depuis le fichier de configuration...")
            config = load_model_config()
            defaults = []
            for model_list in config["defaults"].values():
                defaults.extend(model_list)
            allowed_models = defaults
            logger.debug(f"{len(allowed_models)} modèle(s) chargé(s) depuis la configuration : {allowed_models}")

            # Si la configuration est vide, essaie aussi la base
            if not allowed_models:
                logger.warning("La configuration a renvoyé une liste de modèles vide, repli sur la base...")
                raise ValueError("Configuration vide")
        except Exception as e:  # noqa: BLE001
            # VOLONTAIRE : capture large pour le repli du chargement de configuration
            # Réessaie avec la base si le chargement de la configuration échoue de façon inattendue
            logger.warning(f"Impossible de charger les modèles par défaut depuis la configuration : {e}")
            # Repli : tente de charger tous les modèles actifs depuis MongoDB via le singleton ModelCRUD
            try:
                logger.debug("Tentative de chargement des modèles actifs depuis MongoDB...")
                model_crud = request.app.state.model_crud
                logger.debug("Singleton ModelCRUD récupéré, interrogation des modèles actifs...")

                # Interroge puis convertit immédiatement en liste
                models_list = model_crud.list_models()
                logger.debug(f"{len(models_list)} document(s) de modèle actif trouvé(s) en base")

                allowed_models = [m.get("model_id") for m in models_list if m.get("model_id")]
                logger.debug(f"model_ids extraits : {allowed_models}")

                if allowed_models:
                    logger.debug(f"[OK] Utilisation des modèles actifs depuis la base : {allowed_models}")
                else:
                    logger.error("Aucun modèle actif trouvé en base - allowed_models est vide !")
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Validation des modèles indisponible (aucun modèle en base)",
                    )
            except HTTPException:
                raise
            except Exception:
                # VOLONTAIRE : capture large pour la gestion d'erreur du repli sur la base
                # Journalise l'erreur critique tout en fournissant une réponse HTTP explicite
                logger.exception("CRITIQUE : impossible de charger les modèles depuis la base")
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Validation des modèles indisponible (erreur de base de données)",
                )

    if model_id not in allowed_models:
        logger.error(f"[ERREUR] [validate_model_allowed] Le modèle '{model_id}' N'EST PAS dans allowed_models : {allowed_models}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Le modèle '{model_id}' n'est pas autorisé",
        )

    # Un modèle désactivé par le SuperAdmin est refusé même s'il figure dans les modèles autorisés
    model = request.app.state.model_crud.get_model_by_id(model_id)
    if not model or not model.get("is_active", False):
        logger.error(f"[ERREUR] [validate_model_allowed] Le modèle '{model_id}' est désactivé ou inconnu")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Le modèle '{model_id}' est désactivé",
        )

    logger.debug(f"[OK] [validate_model_allowed] Le modèle '{model_id}' EST autorisé")


# ============================================================================
# APPLICATION DES DROITS SUR LES MODÈLES AU NIVEAU UTILISATEUR (allocation par session)
# ============================================================================

async def validate_model_rights(
    current_user: UserDisplay,
    model_id: str,
    db_client=None
) -> None:
    """
    Applique les droits sur les modèles au niveau utilisateur, par session (option C).

    LOGIQUE :
    - Admin/SuperAdmin : contournement total (le contrôle au niveau organisme suffit)
    - Formé/Formateur : doit avoir model_id dans ses droits de session résolus à l'instant présent

    Args:
        current_user: Utilisateur authentifié (UserDisplay depuis la dépendance Security)
        model_id: L'ID du modèle à valider
        db_client: Client MongoDB (optionnel, récupéré depuis le connecteur si non fourni)

    Raises:
        HTTPException: 403 si un utilisateur non Admin/SuperAdmin n'a pas ce modèle dans ses droits résolus
    """
    # Étape 1 : vérifie le rôle - contournement Admin/SuperAdmin
    if "Admin" in current_user.roles or "SuperAdmin" in current_user.roles:
        logger.debug(
            f"[validate_model_rights] Utilisateur {current_user.email} est Admin/SuperAdmin, "
            f"contournement de la vérification d'allocation pour le modèle '{model_id}'"
        )
        return  # ← CONTOURNEMENT POUR ADMIN/SUPERADMIN

    # Étape 2 : pour Formé/Formateur, résout les droits à l'instant présent
    logger.debug(
        f"[validate_model_rights] Utilisateur {current_user.email} est Formé/Formateur, "
        f"vérification de l'allocation de session pour le modèle '{model_id}'"
    )

    if db_client is None:
        mongo = MongoAccess()
        db_client = mongo.db

    try:
        # Résout les droits à l'instant présent
        model_rights = resolve_model_rights(
            user_id=str(current_user.id),
            timestamp=datetime.now(timezone.utc),
            db_client=db_client,
            user_roles=current_user.roles,
            user_org_id=str(current_user.organism_id) if current_user.organism_id else None
        )

        # Étape 3 : vérifie que le modèle demandé figure dans les droits résolus
        if model_id not in model_rights:
            available_str = ", ".join(sorted(model_rights)) if model_rights else "aucun"
            logger.warning(
                f"[validate_model_rights] L'utilisateur {current_user.email} a demandé le modèle '{model_id}' "
                f"mais il ne figure pas dans ses droits résolus : {model_rights}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Vous n'avez pas accès à ce modèle dans votre session actuelle. "
                       f"Modèles disponibles: {available_str}"
            )

        logger.debug(
            f"[validate_model_rights] Le modèle '{model_id}' EST dans les droits résolus de l'utilisateur"
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            f"[validate_model_rights] Erreur lors de la résolution des droits sur les modèles pour {current_user.email}"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erreur lors de la validation de l'accès au modèle"
        )


# ============================================================================
# DÉPENDANCE D'APPLICATION DU BUDGET
# ============================================================================

async def check_budget(
    response: Response,
    current_user: UserDisplay = Depends(get_current_user),
) -> UserDisplay:
    """
    Vérifie le budget du mois calendaire à partir du registre de consommation.

    Deux plafonds, en euros, réglables (voir /reglages) et appliqués au prix facturé (coût converti, marge comprise) :
      - plafond de l'organisme (dur) : atteint ou dépassé, tous les utilisateurs de l'organisme reçoivent un 402 ;
      - plafond de l'utilisateur (souple) : jamais bloquant, il déclenche seulement l'avertissement.

    À 95 % ou plus d'un des deux plafonds (sans blocage), la réponse porte :
      - X-Budget-Warning : "true"
      - X-Budget-Remaining : "<montant en euros>", le plus petit des deux restes.

    Un SuperAdmin sans organisme n'a pas de plafond d'organisme.

    Le contrôle a lieu avant l'appel au fournisseur, sans verrou : des requêtes simultanées peuvent dépasser un peu
    le plafond, d'au plus le coût des appels en cours.

    Raises:
        HTTPException (402): Si le plafond de l'organisme est atteint
    """

    etat = BudgetService().evaluer(current_user.email, current_user.organism_id)

    logger.debug(
        f"[INSPECT] [check_budget] Utilisateur : {current_user.email}, prix utilisateur : "
        f"€{micro_euros_vers_euros(etat.prix_utilisateur_micros)}, plafond utilisateur : "
        f"€{micro_euros_vers_euros(etat.plafond_utilisateur_micros)}, organisme : {current_user.organism_id}"
    )

    if etat.organisme_depasse:
        consomme = round(micro_euros_vers_euros(etat.prix_organisme_micros), 2)
        plafond = round(micro_euros_vers_euros(etat.plafond_organisme_micros), 2)
        logger.warning(
            f"[ERREUR] [check_budget] L'organisme {current_user.organism_id} a atteint son plafond "
            f"(€{consomme} >= €{plafond}), requête de {current_user.email} refusée"
        )
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Budget mensuel dépassé. La consommation de votre organisme ce mois-ci est de €{consomme}, "
                f"la limite est de €{plafond}."
            ),
        )

    if etat.en_alerte:
        restant = round(micro_euros_vers_euros(etat.restant_micros), 2)
        logger.info(f"[AVERTISSEMENT]  [check_budget] {current_user.email} approche d'un plafond, reste €{restant}")
        response.headers["X-Budget-Warning"] = "true"
        response.headers["X-Budget-Remaining"] = str(restant)

    return current_user
