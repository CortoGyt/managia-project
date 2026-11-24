import os
from datetime import timedelta

from app.auth.oauth2 import create_session_token


def est_mail_active() -> bool:
    """Interrupteur global d'envoi de mail réel (SES).

    Désactivé par défaut (MAIL_ENABLED absent ou falsy) : tant qu'aucun domaine d'envoi n'est
    configuré/vérifié, toute tentative d'envoi réel échouerait. Le code d'envoi reste en place,
    mais tout bascule sur DryRunMailer (écriture de l'email dans logs/mail_dry_run), même si des
    identifiants AWS sont présents dans l'environnement.
    Pour réactiver l'envoi réel : MAIL_ENABLED=true (+ identifiants AWS + domaine vérifié).
    """
    return os.getenv("MAIL_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")


def construire_chemin_activation(email: str, session_name: str = "password_reset", token: str | None = None) -> str:
    """Chemin relatif du lien d'activation / réinitialisation : `/sign-up?session_token=...`.

    Chemin relatif volontairement : le front le préfixe avec sa propre origine (window.location.origin),
    ce qui évite de dépendre de FRONTEND_BASE_URL (dont la valeur par défaut pointe vers l'IP de prod).

    `token` : réutilise un token déjà généré (même token que celui envoyé par mail, valable 1 jour)
    au lieu d'en émettre un second. Si absent, un nouveau token est généré ici.
    """
    token = token or create_session_token(email=email, session_name=session_name, expires_delta=timedelta(days=1))
    return f"/sign-up?session_token={token}"
