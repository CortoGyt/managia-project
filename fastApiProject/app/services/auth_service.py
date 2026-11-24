from app.core.audit import AuditAction, tracer_audit
from app.core.error_handler import journaliser_evenement_securite
from app.core.exceptions import AuthenticationException, AuthorizationException
from app.core.logger import get_logger
from app.core.security import (
    empreinte_mot_de_passe,
    hacher_mot_de_passe,
    verifier_token_session,
)
from app.core.validators import valider_mot_de_passe
from app.crud.users_crud import UserCRUD
from app.models.users_model import UserInDB
from app.services.base import ServiceBase
from fastapi import HTTPException, status

logger = get_logger(__name__)


class AuthService(ServiceBase):
    """Service d'authentification.

    REFACTORISÉ : étend désormais ServiceBase pour un accès MongoDB cohérent.
    """
    def __init__(self):
        super().__init__()
        self.crud = UserCRUD()

    def authentifier(self, username: str, password: str) -> UserInDB:
        """
        Vérifie les identifiants et applique les règles d'état du compte.

        Renvoie UserInDB en cas de succès.
        Lève AuthenticationException ou AuthorizationException en cas d'échec.
        """
        user = self.crud.authentifier_utilisateur(username, password)

        if not user:
            journaliser_evenement_securite("failed_login", username, reason="invalid_credentials")
            raise AuthenticationException(
                message="Email ou mot de passe invalide",
                log_details=f"Échec de connexion pour l'utilisateur : {username}"
            )

        user_email = user.email if hasattr(user, "email") else user.get("email")
        is_configured = user.is_configured if hasattr(user, "is_configured") else user.get("is_configured", False)
        is_active = user.is_active if hasattr(user, "is_active") else user.get("is_active", True)

        if not is_configured:
            journaliser_evenement_securite("login_blocked", user_email, reason="account_not_configured")
            raise AuthenticationException(
                message="La configuration de votre compte n'est pas terminée. Veuillez vérifier votre email.",
                log_details=f"Connexion bloquée pour un compte non configuré : {user_email}"
            )

        if not is_active:
            journaliser_evenement_securite("login_blocked", user_email, reason="account_disabled")
            raise AuthorizationException(
                message="Votre compte a été désactivé.",
                log_details=f"Connexion bloquée pour un compte désactivé : {user_email}"
            )

        logger.info(f"Utilisateur {user_email} authentifié avec succès")
        return user

    def finaliser_inscription(self, token: str, password: str) -> dict:
        """
        Pose le mot de passe d'un utilisateur à partir d'un lien à token (email).

        Sert deux cas, qui partagent le même lien `/sign-up?session_token=...` et le même
        endpoint côté front :
        - Première activation (compte encore en attente d'activation, mot de passe à l'état
          PENDING, créé par invitation/import CSV) : pose le mot de passe ET active le compte
          (is_configured=True, is_active=True).
        - Réinitialisation d'un compte déjà configuré (lien envoyé via
          "Envoyer une réinitialisation de mot de passe") : pose uniquement le nouveau
          mot de passe, sans toucher à is_configured/is_active (un compte désactivé par
          un admin reste désactivé après réinitialisation de son mot de passe).

        AVANT CE FIX : le second cas levait systématiquement une 400 "Ce compte a déjà
        été configuré", ce qui fait qu'aucune réinitialisation de mot de passe ne
        fonctionnait jamais pour un compte déjà actif.
        """
        # Valide D'ABORD que le mot de passe respecte les exigences de sécurité (avant la validation du jeton)
        # Ainsi, l'utilisateur reçoit immédiatement le retour d'erreur sur le mot de passe
        is_valid, error_message = valider_mot_de_passe(password)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=error_message,
            )

        try:
            token_data = verifier_token_session(token)
            email = token_data["sub"]
        except (ValueError, KeyError, HTTPException):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le lien d'activation est invalide ou a expiré.",
            )

        users_col = self.obtenir_collection("users_db")
        user = users_col.find_one({"email": email})
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur non trouvé.")

        # Lien à usage unique : refusé si le mot de passe a changé depuis l'envoi du lien
        if "pwd" in token_data and token_data["pwd"] != empreinte_mot_de_passe(user.get("hashed_password") or ""):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le lien d'activation est invalide ou a expiré.",
            )

        is_first_activation = user.get("hashed_password") == "PENDING"  # pragma: allowlist secret

        update_fields = {"hashed_password": hacher_mot_de_passe(password)}
        if is_first_activation:
            update_fields["is_configured"] = True
            update_fields["is_active"] = True

        result = users_col.update_one({"email": email}, {"$set": update_fields})
        if result.modified_count == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erreur lors de la mise à jour du compte.",
            )

        organisme = str(user.get("organism_id")) if user.get("organism_id") else None
        type_operation = "activation" if is_first_activation else "reinitialisation"
        tracer_audit(logger, AuditAction.USER_PASSWORD_SET, email, email, organisme, {"type": type_operation})

        if is_first_activation:
            return {"message": "Compte configuré avec succès."}

        return {"message": "Mot de passe mis à jour avec succès."}
