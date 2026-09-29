"""
Configuration et utilitaires de limitation de débit pour l'application FastAPI.

Ce module fournit une configuration de limitation de débit utilisable dans toute
l'application pour prévenir les abus et garantir un usage équitable de l'API.

Paliers de limitation :
- STRICT : 20 requêtes/minute (Auth, Login, réinitialisation du mot de passe - protection contre le brute force)
- MODÉRÉ : 30 requêtes/minute (opérations sur les données, imports CSV, génération de PDF)
- STANDARD : 100 requêtes/minute (endpoints généraux de l'API)
- ÉLEVÉ : 200 requêtes/minute (documentation, endpoints à forte lecture)
"""

from fastapi import FastAPI

# Constantes de limitation de débit
RATE_LIMIT_AUTH = "20/minute"  # Limite stricte pour les endpoints d'authentification (protection contre le brute force)
RATE_LIMIT_DATA_OPS = "30/minute"  # Limite modérée pour les opérations intensives sur les données
RATE_LIMIT_STANDARD = "100/minute"  # Limite standard pour la plupart des endpoints
RATE_LIMIT_HIGH = "200/minute"  # Limite plus élevée pour les endpoints à forte lecture

# Correspondance de configuration selon le type d'endpoint
RATE_LIMIT_CONFIG = {
    "auth": RATE_LIMIT_AUTH,  # connexion, réinitialisation du mot de passe, création d'utilisateur
    "data_operation": RATE_LIMIT_DATA_OPS,  # import CSV, nettoyage de données
    "pdf_maker": RATE_LIMIT_DATA_OPS,  # génération de PDF - coûteux en calcul
    "facture_pdf_maker": RATE_LIMIT_DATA_OPS,  # génération de PDF de facture
    "image": RATE_LIMIT_DATA_OPS,  # traitement d'images
    "video": RATE_LIMIT_DATA_OPS,  # traitement de vidéos
    "file_import": RATE_LIMIT_DATA_OPS,  # imports de fichiers
    "documentation": RATE_LIMIT_HIGH,  # endpoints de documentation - lecture seule
    "users": RATE_LIMIT_STANDARD,  # gestion des utilisateurs
    "sessions": RATE_LIMIT_STANDARD,  # gestion des sessions
    "prompts": RATE_LIMIT_STANDARD,  # opérations sur les requêtes
}

def get_rate_limit_for_endpoint(endpoint_type: str) -> str:
    """
    Renvoie la limite de débit appropriée pour un type d'endpoint.

    Args:
        endpoint_type: Type d'endpoint (ex. : 'auth', 'data_operation', 'users')

    Returns:
        Chaîne de limite de débit au format "requêtes/période" (ex. : "20/minute")
    """
    return RATE_LIMIT_CONFIG.get(endpoint_type, RATE_LIMIT_STANDARD)


def apply_rate_limits(app: FastAPI, limiter) -> None:
    """
    Applique les limites de débit aux routeurs de l'application FastAPI.

    Cette fonction peut être appelée après l'inclusion de tous les routeurs pour
    appliquer une limitation de débit cohérente dans toute l'application.

    Args:
        app: Instance de l'application FastAPI
        limiter: Instance Limiter de slowapi

    Usage :
        from app.core.rate_limit import apply_rate_limits

        # Dans main.py, après avoir inclus tous les routeurs :
        # apply_rate_limits(app, limiter)
    """
    # Note : la limitation de débit directe sur les routeurs après inclusion n'est pas facilement disponible
    # Utilisez plutôt le limiter directement dans les décorateurs d'endpoint


# Documentation d'exemple d'utilisation :
"""
Pour appliquer une limitation de débit à un endpoint dans un routeur :

from fastapi import APIRouter, Depends
from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.rate_limit import RATE_LIMIT_AUTH, RATE_LIMIT_STANDARD

# Dans votre fichier de routeur :
limiter = Limiter(key_func=get_remote_address)
router = APIRouter()

# Pour les endpoints d'authentification (limite stricte) :
@router.post("/login")
@limiter.limit(RATE_LIMIT_AUTH)
async def login(request: Request, credentials: LoginRequest):
    # implémentation de l'endpoint
    pass

# Pour les endpoints standards :
@router.get("/users/{user_id}")
@limiter.limit(RATE_LIMIT_STANDARD)
async def get_user(request: Request, user_id: str):
    # implémentation de l'endpoint
    pass
"""
