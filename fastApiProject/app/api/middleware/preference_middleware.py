import re
from typing import ClassVar

import jwt
from app.api.dependencies import obtenir_roles_utilisateur_par_email
from app.core.config import settings
from app.core.logger import get_logger
from app.crud.organismes_crud import OrganismeCRUD
from app.crud.preferences_crud import preferences_crud
from app.crud.users_crud import UserCRUD
from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = get_logger(__name__)


class PreferenceMiddleware(BaseHTTPMiddleware):
    """
    Middleware qui valide l'existence de l'organisme et charge les modèles autorisés pour chaque requête.
    Ajoute org_id et allowed_models à request.state pour une utilisation en aval.
    """

    # Routes ne nécessitant pas de contexte d'organisme
    SKIP_ROUTES: ClassVar[list[str]] = [
        "/docs",
        "/openapi.json",
        "/health",
        "/redoc",
        "/auth",  # Les endpoints d'authentification n'ont pas besoin de contexte d'organisme
        # Endpoints propres à l'utilisateur qui n'ont pas besoin de validation d'organisme (juste l'authentification)
        "/prompts/list_prompt_user",
        "/prompts/list_prompts_page",  # N'a pas non plus besoin d'organisme
        "/prompts/list_comparisons_user",
    ]

    # Routes nécessitant un contexte d'organisme
    PROTECTED_ROUTES: ClassVar[list[str]] = [
        "/prompts/create_prompt",  # Création d'une conversation/requête
        "/prompts/compare",  # Comparaison de modèles
        "/images/generate-image",  # Génération d'image
        "/videos/generate-video"  # Génération de vidéo
    ]

    async def dispatch(self, request: Request, call_next):
        logger.debug(f"[PreferenceMiddleware] Chemin : {request.url.path} | Méthode : {request.method}")

        # 1. Gère les requêtes préliminaires CORS (preflight) - laisse le middleware CORS de FastAPI s'en occuper
        if request.method == "OPTIONS":
            logger.debug("[OK] Requête préliminaire CORS (OPTIONS) ignorée")
            return await call_next(request)

        # Normalise le chemin pour retirer le préfixe /api avant la correspondance des routes
        normalized_path = self._normaliser_chemin(request.url.path)
        logger.debug(f"Chemin normalisé : {normalized_path}")

        # 2. Ignore les routes de documentation/authentification - elles n'ont pas besoin de contexte d'organisme
        for skip_route in self.SKIP_ROUTES:
            if normalized_path.startswith(skip_route):
                logger.debug(f"[OK] Route {skip_route} ignorée")
                return await call_next(request)

        # 2. Vérifie si la route nécessite un contexte d'organisme
        requires_org = False
        for route_protegee in self.PROTECTED_ROUTES:
            if normalized_path.startswith(route_protegee):
                requires_org = True
                logger.debug(f"[OK] La route nécessite un contexte d'organisme : {route_protegee}")
                break

        if requires_org:
            # Vérifie D'ABORD si l'utilisateur est SuperAdmin (le SuperAdmin contourne l'exigence d'organisme)
            email = self._extraire_email_utilisateur_du_jwt(request)
            if email:
                # Lectures MongoDB dans le pool de threads : le middleware ne fige plus la boucle
                roles = await run_in_threadpool(obtenir_roles_utilisateur_par_email, email)
                logger.debug(f"[AUTH] Email utilisateur : {email}, rôles : {roles}")

                if "SuperAdmin" in roles:
                    logger.debug("[OK] SuperAdmin détecté - contournement du contrôle d'organisme, chargement de TOUS les modèles")
                    request.state.org_id = "superadmin"
                    all_models = self._obtenir_tous_les_modeles_actifs(request)
                    request.state.allowed_models = all_models
                    logger.debug(f"[OK] allowed_models du SuperAdmin : {request.state.allowed_models}")
                    response = await call_next(request)
                    return response

            # Pas SuperAdmin → org_id requis
            org_id = self._extraire_id_organisme(request)
            logger.debug(f"[INSPECTION] org_id extrait : {org_id}")

            if not org_id:
                logger.error(f"[ERREUR] Aucun org_id trouvé pour la route protégée {request.url.path}")
                return JSONResponse(
                    status_code=401,
                    content={"detail": "ID d'organisme manquant. Fournissez-le via l'en-tête X-Organism-ID ou le paramètre de requête org_id"}
                )

            try:
                # 3. Vérifie que l'organisme existe
                organisms_crud = OrganismeCRUD()
                org = await run_in_threadpool(organisms_crud.obtenir_organisme, org_id)
                if not org:
                    logger.error(f"[ERREUR] Organisme introuvable : {org_id}")
                    return JSONResponse(
                        status_code=404,
                        content={"detail": f"Organisme '{org_id}' introuvable"}
                    )

                # 4. Récupère les modèles autorisés (cache → base de données → valeurs par défaut)
                allowed_models = await preferences_crud.obtenir_modeles_autorises_organisme(org_id)
                logger.debug(f"[OK] allowed_models chargés pour {org_id} : {allowed_models}")

                # 5. Ajoute au contexte de la requête
                request.state.org_id = org_id
                request.state.allowed_models = allowed_models
                logger.debug(f"[OK] Définition de request.state.org_id={org_id}, request.state.allowed_models={allowed_models}")

            except Exception:
                # INTENTIONNEL : capture les erreurs inattendues en dernier recours
                # Journalise la trace complète pour le débogage
                logger.exception(f"[ERREUR] Erreur inattendue lors de la validation de l'organisme pour {org_id}")
                return JSONResponse(
                    status_code=500,
                    content={"detail": "Erreur interne du serveur lors de la validation de l'organisme"}
                )

        response = await call_next(request)
        return response

    def _normaliser_chemin(self, path: str) -> str:
        """Retire le préfixe /api s'il est présent, pour la correspondance des routes."""
        if path.startswith("/api"):
            return path[4:]
        return path

    def _extraire_email_utilisateur_du_jwt(self, request: Request) -> str | None:
        """Extrait l'email de l'utilisateur depuis le jeton JWT présent dans le cookie ou l'en-tête."""
        try:
            # Essaie d'abord le cookie (le plus sûr)
            token = request.cookies.get("access_token")
            if not token:
                # Essaie l'en-tête Authorization
                auth_header = request.headers.get("Authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header[7:]

            if not token:
                logger.debug("Aucun jeton JWT trouvé dans le cookie ou l'en-tête")
                return None

            payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
            email = payload.get("sub")
            if email:
                logger.debug(f"  - Email depuis le JWT : {email}")
                return email
        except jwt.PyJWTError as e:
            logger.warning(f"Échec du décodage du JWT : {str(e)[:50]}")
        except Exception as e:  # noqa: BLE001
            # INTENTIONNEL : dégradation gracieuse, repli sur None en cas d'échec d'analyse du JWT
            # Gère avec souplesse les erreurs inattendues d'analyse du JWT
            logger.warning(f"Erreur lors de l'extraction de l'email depuis le JWT : {e}")

        return None

    def _obtenir_tous_les_modeles_actifs(self, request: Request) -> list:
        """Récupère tous les modèles actifs pour le SuperAdmin (depuis la base de données uniquement)."""
        try:
            # Pour le SuperAdmin, interroge la base via le singleton ModelCRUD pour TOUS les modèles actifs (pas limité à la configuration)
            model_crud = request.app.state.model_crud
            models = model_crud.lister_modeles()
            all_models = []
            for m in models:
                if m.get("model_id"):
                    all_models.append(m.get("model_id"))
            logger.debug(f"[OK] {len(all_models)} modèles actifs chargés depuis la base pour le SuperAdmin")
            return all_models
        except Exception as e:  # noqa: BLE001
            # INTENTIONNEL : dégradation gracieuse, repli sur [] en cas d'échec de la requête sur les modèles
            # Non bloquant : renvoie une liste vide si la requête en base échoue, le middleware continue
            logger.error(f"Erreur lors du chargement de tous les modèles actifs pour le SuperAdmin : {e}")
            return []

    def _extraire_id_organisme(self, request: Request) -> str | None:
        """
        Extrait org_id (par ordre de priorité) depuis :
        1. L'organisme du compte authentifié (jeton JWT) : jamais remplacé par une valeur du client
        2. L'en-tête X-Organism-ID
        3. Le paramètre de requête org_id
        4. Le chemin de l'URL (pour les routes /organismes/{org_id}/...)

        Les points 2 à 4 ne servent que si le compte n'a pas d'organisme. Sinon un utilisateur pourrait
        se faire passer pour un autre organisme et contourner la liste de modèles autorisés du sien.

        Renvoie org_id sous forme de chaîne, ou None.
        """
        # Organisme du compte : prioritaire
        try:
            email = self._extraire_email_utilisateur_du_jwt(request)
            if email:
                user_crud = UserCRUD()
                user = user_crud.obtenir_utilisateur_par_email(email=email)
                if user and user.get("organism_id"):
                    org_id = str(user.get("organism_id"))
                    logger.debug(f"  - org_id depuis user.organism_id du JWT : {org_id}")
                    return org_id
        except Exception as e:  # noqa: BLE001
            # INTENTIONNEL : dégradation gracieuse, repli sur les valeurs de la requête si la recherche échoue
            logger.debug(f"Impossible d'extraire org_id depuis le JWT : {e}")

        # Compte sans organisme : essaie l'en-tête
        org_id = request.headers.get("X-Organism-ID")
        if org_id:
            logger.debug(f"  - org_id depuis l'en-tête : {org_id}")
            return org_id

        # Essaie le paramètre de requête
        org_id = request.query_params.get("org_id")
        if org_id:
            logger.debug(f"  - org_id depuis le paramètre de requête : {org_id}")
            return org_id

        # Essaie le chemin de l'URL (/organismes/{org_id}/...)
        normalized_path = self._normaliser_chemin(request.url.path)
        match = re.match(r"^/organismes/([^/]+)", normalized_path)
        if match:
            org_id = match.group(1)
            logger.debug(f"  - org_id depuis le chemin de l'URL : {org_id}")
            return org_id

        return None
