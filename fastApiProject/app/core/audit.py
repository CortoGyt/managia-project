"""
Constantes et utilitaires de journalisation d'audit pour les opérations d'écriture critiques pour la conformité.

Périmètre phase 6B : 19 points d'audit répartis en 5 catégories
- Authentification (3) : connexion réussie/échouée, déconnexion
- Gestion des utilisateurs (4) : création, mise à jour, suppression, réinitialisation du mot de passe
- Gestion des organismes (8) : CRUD + assignation d'admin + gestion des groupes
- Import CSV (3) : traitement, confirmation, erreurs
- Opérations admin (1) : bascule de modèle

Hors périmètre (phases futures) :
- Gestion des sessions (opérationnel, pas de la conformité)
- Génération de contenu (pas des opérations d'écriture)
- Commentaires (faible valeur)
- Opérations de lecture, opérations de cache internes

Motif : [AUDIT] {ACTION} | Acteur : {actor} | Cible : {target} | Organisme : {org_id} | Détails : {details} | Résultat : {result}

Sécurité : ne jamais journaliser les mots de passe, jetons ou contenus sensibles.
"""

from enum import Enum
from typing import Any


class AuditAction(str, Enum):
    """Énumération des actions auditables (périmètre phase 6B : opérations d'écriture critiques pour la conformité)."""

    # AUTHENTIFICATION (3)
    USER_LOGIN = "USER_LOGIN"
    USER_LOGIN_FAILED = "USER_LOGIN_FAILED"
    USER_LOGOUT = "USER_LOGOUT"

    # GESTION DES UTILISATEURS (4)
    USER_CREATE = "USER_CREATE"
    USER_UPDATE = "USER_UPDATE"
    USER_DELETE = "USER_DELETE"
    USER_PASSWORD_RESET = "USER_PASSWORD_RESET"

    # GESTION DES ORGANISMES (8)
    ORGANISME_CREATE = "ORGANISME_CREATE"
    ORGANISME_UPDATE = "ORGANISME_UPDATE"
    ORGANISME_DELETE = "ORGANISME_DELETE"
    ORGANISME_ADMIN_ADD = "ORGANISME_ADMIN_ADD"
    ORGANISME_ADMIN_REMOVE = "ORGANISME_ADMIN_REMOVE"
    ORGANISME_ADMIN_PRIMARY_TRANSFER = "ORGANISME_ADMIN_PRIMARY_TRANSFER"
    ORGANISME_GROUP_ADD = "ORGANISME_GROUP_ADD"
    ORGANISME_GROUP_DELETE = "ORGANISME_GROUP_DELETE"

    # IMPORT CSV (3)
    CSV_IMPORT_PROCESS = "CSV_IMPORT_PROCESS"
    CSV_IMPORT_CONFIRM = "CSV_IMPORT_CONFIRM"
    CSV_IMPORT_ERROR = "CSV_IMPORT_ERROR"

    # OPÉRATIONS ADMIN (1)
    ADMIN_MODEL_TOGGLE = "ADMIN_MODEL_TOGGLE"


class AuditResult(str, Enum):
    """Statut de résultat pour les événements d'audit."""
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    PARTIAL = "PARTIAL"  # Pour les opérations partiellement réussies (ex. : CSV avec quelques erreurs)


def build_audit_log(
    action: AuditAction,
    actor_email: str,
    target: str | None = None,
    org_id: str | None = None,
    details: dict[str, Any] | None = None,
    result: AuditResult = AuditResult.SUCCESS,
    error_reason: str | None = None,
) -> str:
    """
    Construit un message de journal d'audit structuré.

    Args:
        action: Valeur de l'énumération AuditAction
        actor_email: Email de l'utilisateur effectuant l'action
        target: Cible de l'action (email, ID, nom) - optionnel
        org_id: ID de l'organisme - optionnel mais recommandé
        details: Dict de contexte supplémentaire (nombre, champs modifiés, etc.)
        result: SUCCESS, FAILURE ou PARTIAL
        error_reason: Motif d'erreur lisible (pour les échecs)

    Returns:
        str: Message de journal d'audit formaté, prêt à être journalisé

    Example:
        log_msg = build_audit_log(
            action=AuditAction.USER_CREATE,
            actor_email="admin@org.com",
            target="newuser@org.com",
            org_id="org123",
            details={"role": "Formateur", "groupe": "Group1"},
            result=AuditResult.SUCCESS
        )
        logger.info(log_msg)
    """
    parts = [f"[AUDIT] {action.value}"]

    if actor_email:
        parts.append(f"Acteur : {actor_email}")

    if target:
        parts.append(f"Cible : {target}")

    if org_id:
        parts.append(f"Organisme : {org_id}")

    if details:
        # Formate le dict details en paires clé=valeur
        detail_str = " | ".join([f"{k}={v}" for k, v in details.items()])
        parts.append(f"Détails : {detail_str}")

    if error_reason and result == AuditResult.FAILURE:
        parts.append(f"Erreur : {error_reason}")

    parts.append(f"Résultat : {result.value}")

    return " | ".join(parts)
