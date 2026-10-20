import hashlib

import bcrypt
from app.core.config import settings
from fastapi import HTTPException
from jose import JWTError, jwt
from starlette import status

credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Impossible de valider les identifiants",
        headers={"WWW-Authenticate": "Bearer"},
    )


def hash_password(password):
    """
    Hash le mot de passe avec bcrypt.

    Args:
        password (str): Le mot de passe à hasher.

    Returns:
        str: Le mot de passe hashé.
    """
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password, hashed_password):
    """
    Vérifie si le mot de passe correspond au mot de passe hashé.

    Args:
        password (str): Le mot de passe à vérifier.
        hashed_password (str): Le mot de passe hashé.

    Returns:
        bool: True si le mot de passe correspond, False sinon.
    """
    return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))


def verify_access_token(token: str) -> str:
    """
    Vérifie l'access token et retourne le nom d'utilisateur.

    Args:
        token (str): L'access token à vérifier.

    Returns:
        str: Le nom d'utilisateur.

    Raises:
        HTTPException: Si le token est invalide ou si le nom d'utilisateur est absent du token.
    """
    credentials_exception = credentials
    try:
        payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        return username
    except JWTError:
        raise credentials_exception


def empreinte_mot_de_passe(hashed_password: str) -> str:
    """
    Empreinte courte du mot de passe haché, placée dans les liens d'activation et de réinitialisation.

    Dès que le mot de passe change, l'empreinte ne correspond plus : le lien ne sert qu'une fois.

    Args:
        hashed_password (str): Le mot de passe haché du compte (ou "PENDING" avant activation).

    Returns:
        str: Les 16 premiers caractères du SHA-256 du mot de passe haché.
    """
    return hashlib.sha256(hashed_password.encode("utf-8")).hexdigest()[:16]


def verify_sessions_token(token: str) -> dict:
    """
    Vérifie le token de session (lien d'activation ou de réinitialisation) et retourne son contenu.

    Seul un token créé par create_session_token (revendication "session_name") est accepté :
    un token de connexion ne permet pas de poser un mot de passe.

    Args:
        token (str): Le token de session à vérifier.

    Returns:
        dict: Le contenu du token ("sub" = e-mail, "pwd" = empreinte du mot de passe si le compte existait).

    Raises:
        HTTPException: Si le token est invalide ou si le nom d'utilisateur est absent du token.
    """
    credentials_exception = credentials
    try:
        payload = jwt.decode(token, settings.SECRET_KEY.get_secret_value(), algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None or "session_name" not in payload:
            raise credentials_exception
        return payload
    except JWTError:
        raise credentials_exception
