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

from app.core.config import settings
from fastapi import Request
from jose import JWTError, jwt
from slowapi.util import get_remote_address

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

def cle_utilisateur_ou_ip(request: Request) -> str:
    """
    Clé de limitation de débit : l'utilisateur connecté, à défaut l'adresse IP.

    À utiliser pour les endpoints qui coûtent de l'argent (génération de texte, d'image, de vidéo) :
    le quota est alors propre à chaque utilisateur, et non partagé par tous ceux qui passent par la
    même adresse IP (une salle de classe derrière une seule box, par exemple).

    L'utilisateur est lu dans le jeton de connexion (cookie ou en-tête Authorization) dont la signature
    est vérifiée : un jeton falsifié, expiré ou d'activation retombe sur l'adresse IP, de sorte qu'on ne
    peut pas contourner la limite en inventant des identités.
    """
    token = request.cookies.get("access_token")
    if not token:
        autorisation = request.headers.get("authorization", "")
        if autorisation.lower().startswith("bearer "):
            token = autorisation[7:]
    if token:
        try:
            payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
            if payload.get("sub") and "session_name" not in payload:
                return f"utilisateur:{payload['sub']}"
        except JWTError:
            pass
    return get_remote_address(request)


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
