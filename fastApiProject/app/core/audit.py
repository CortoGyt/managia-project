"""
Constantes et utilitaires de journalisation d'audit pour les opérations d'écriture critiques pour la conformité.

Périmètre : les opérations d'écriture critiques pour la conformité, en six catégories
- Authentification : connexion réussie/échouée, déconnexion
- Gestion des utilisateurs : création, mise à jour, suppression, réinitialisation du mot de passe
- Gestion des organismes : création, mise à jour, suppression, administrateurs
- Gestion des groupes : création, mise à jour, suppression, ajout et retrait d'un membre
- Import CSV : traitement, confirmation
- Opérations admin : bascule de modèle

Hors périmètre :
- Gestion des sessions et des templates (opérationnel, pas de la conformité)
- Génération de contenu (pas des opérations d'écriture)
- Commentaires (faible valeur)
- Opérations de lecture, opérations de cache internes
- Facturation, réglages de facturation, préférences de modèles par organisme, activation de compte
  (écritures non tracées à ce jour)

Motif : [AUDIT] {ACTION} | Acteur : {actor} | Cible : {target} | Organisme : {org_id} | Détails : {details} | Résultat : {result}

Sécurité : ne jamais journaliser les mots de passe, jetons ou contenus sensibles.
"""

from enum import Enum
from typing import Any


class AuditAction(str, Enum):
    """Énumération des actions auditables (opérations d'écriture critiques pour la conformité)."""

    # AUTHENTIFICATION
    USER_LOGIN = "USER_LOGIN"
    USER_LOGIN_FAILED = "USER_LOGIN_FAILED"
    USER_LOGOUT = "USER_LOGOUT"

    # GESTION DES UTILISATEURS
    USER_CREATE = "USER_CREATE"
    USER_UPDATE = "USER_UPDATE"
    USER_DELETE = "USER_DELETE"
    USER_PASSWORD_RESET = "USER_PASSWORD_RESET"

    # GESTION DES ORGANISMES
    ORGANISME_CREATE = "ORGANISME_CREATE"
    ORGANISME_UPDATE = "ORGANISME_UPDATE"
    ORGANISME_DELETE = "ORGANISME_DELETE"
    ORGANISME_ADMIN_ADD = "ORGANISME_ADMIN_ADD"
    ORGANISME_ADMIN_REMOVE = "ORGANISME_ADMIN_REMOVE"
    ORGANISME_ADMIN_PRIMARY_TRANSFER = "ORGANISME_ADMIN_PRIMARY_TRANSFER"

    # GESTION DES GROUPES
    GROUP_CREATE = "GROUP_CREATE"
    GROUP_UPDATE = "GROUP_UPDATE"
    GROUP_DELETE = "GROUP_DELETE"
    GROUP_MEMBER_ADD = "GROUP_MEMBER_ADD"
    GROUP_MEMBER_REMOVE = "GROUP_MEMBER_REMOVE"

    # IMPORT CSV
    CSV_IMPORT_PROCESS = "CSV_IMPORT_PROCESS"
    CSV_IMPORT_CONFIRM = "CSV_IMPORT_CONFIRM"

    # OPÉRATIONS ADMIN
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
        detail_paires = []
        for cle, valeur in details.items():
            detail_paires.append(f"{cle}={valeur}")
        detail_str = " | ".join(detail_paires)
        parts.append(f"Détails : {detail_str}")

    if error_reason and result == AuditResult.FAILURE:
        parts.append(f"Erreur : {error_reason}")

    parts.append(f"Résultat : {result.value}")

    return " | ".join(parts)
