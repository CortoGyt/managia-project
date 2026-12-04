"""
Constantes et utilitaires de journalisation d'audit pour les opérations d'écriture critiques pour la conformité.

Périmètre : les opérations d'écriture critiques pour la conformité, en neuf catégories
- Authentification : connexion réussie/échouée, déconnexion, activation de compte ou mot de passe posé par un lien
- Gestion des utilisateurs : création, mise à jour, suppression, réinitialisation du mot de passe
- Gestion des organismes : création, mise à jour, suppression, administrateurs
- Gestion des groupes : création, mise à jour, suppression, ajout et retrait d'un membre
- Import CSV : traitement, confirmation
- Opérations admin : bascule de modèle
- Facturation : création, génération depuis la consommation, avoir, modification, émission, marquage payée, suppression
- Réglages : réglages globaux, organisme émetteur des factures, réglages d'un organisme
- Modèles : création d'un modèle, préférences de modèles d'un organisme

Hors périmètre :
- Gestion des sessions et des templates (opérationnel, pas de la conformité)
- Génération de contenu (pas des opérations d'écriture)
- Commentaires (faible valeur)
- Opérations de lecture, opérations de cache internes

Motif : [AUDIT] {ACTION} | Acteur : {actor} | Cible : {target} | Organisme : {org_id} | Détails : {details} | Résultat : {result}

Sécurité : ne jamais journaliser les mots de passe, jetons ou contenus sensibles.
"""

from collections.abc import Callable
from datetime import datetime
from enum import Enum
from typing import Any

from app.core.exceptions import AppException
from fastapi import HTTPException


class AuditAction(str, Enum):
    """Énumération des actions auditables (opérations d'écriture critiques pour la conformité)."""

    # AUTHENTIFICATION
    USER_LOGIN = "USER_LOGIN"
    USER_LOGIN_FAILED = "USER_LOGIN_FAILED"
    USER_LOGOUT = "USER_LOGOUT"
    USER_PASSWORD_SET = "USER_PASSWORD_SET"  # pragma: allowlist-secret # mot de passe posé par un lien (activation ou réinitialisation)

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

    # SESSIONS
    SESSION_CREATE = "SESSION_CREATE"
    SESSION_UPDATE = "SESSION_UPDATE"
    SESSION_DELETE = "SESSION_DELETE"
    SESSION_COMPLETE = "SESSION_COMPLETE"

    # TEMPLATES DE SESSION
    SESSION_TEMPLATE_CREATE = "SESSION_TEMPLATE_CREATE"
    SESSION_TEMPLATE_UPDATE = "SESSION_TEMPLATE_UPDATE"
    SESSION_TEMPLATE_DELETE = "SESSION_TEMPLATE_DELETE"
    SESSION_TEMPLATE_CLONE = "SESSION_TEMPLATE_CLONE"

    # COMMENTAIRES
    COMMENT_DELETE = "COMMENT_DELETE"

    # IMPORT CSV
    CSV_IMPORT_PROCESS = "CSV_IMPORT_PROCESS"
    CSV_IMPORT_CONFIRM = "CSV_IMPORT_CONFIRM"

    # OPÉRATIONS ADMIN
    ADMIN_MODEL_TOGGLE = "ADMIN_MODEL_TOGGLE"

    # FACTURATION
    FACTURE_CREATE = "FACTURE_CREATE"
    FACTURE_GENERATE = "FACTURE_GENERATE"
    FACTURE_CREDIT_NOTE = "FACTURE_CREDIT_NOTE"
    FACTURE_UPDATE = "FACTURE_UPDATE"
    FACTURE_ISSUE = "FACTURE_ISSUE"
    FACTURE_MARK_PAID = "FACTURE_MARK_PAID"
    FACTURE_DELETE = "FACTURE_DELETE"

    # RÉGLAGES
    SETTINGS_UPDATE = "SETTINGS_UPDATE"
    SETTINGS_BILLING_UPDATE = "SETTINGS_BILLING_UPDATE"
    SETTINGS_ORG_UPDATE = "SETTINGS_ORG_UPDATE"

    # MODÈLES
    MODEL_CREATE = "MODEL_CREATE"
    MODEL_PREFERENCES_UPDATE = "MODEL_PREFERENCES_UPDATE"


class AuditResult(str, Enum):
    """Statut de résultat pour les événements d'audit."""
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    PARTIAL = "PARTIAL"  # Pour les opérations partiellement réussies (ex. : CSV avec quelques erreurs)


def construire_trace_audit(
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
        log_msg = construire_trace_audit(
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


def tracer_audit(
    journal,
    action: AuditAction,
    acteur_email: str,
    cible: str | None = None,
    org_id: str | None = None,
    details: dict[str, Any] | None = None,
    erreur: Exception | None = None,
) -> None:
    """
    Écrit une ligne d'audit dans le journal donné : SUCCESS en niveau INFO, FAILURE en niveau WARNING.

    Args:
        journal: logger du module appelant (la ligne garde ainsi le nom de son module)
        action: valeur de l'énumération AuditAction
        acteur_email: email de l'utilisateur qui agit
        cible: cible de l'action (email, identifiant, nom) - optionnel
        org_id: ID de l'organisme concerné - optionnel
        details: dict de contexte supplémentaire
        erreur: exception à l'origine d'un échec ; son absence signifie un succès
    """
    echec = erreur is not None
    message = construire_trace_audit(
        action=action,
        actor_email=acteur_email,
        target=cible,
        org_id=org_id,
        details=details,
        result=AuditResult.FAILURE if echec else AuditResult.SUCCESS,
        error_reason=str(erreur) if echec else None,
    )
    if echec:
        journal.warning(message)
    else:
        journal.info(message)


def cible_avec_nom(nom: str | None, identifiant: str) -> str:
    """Cible lisible d'une trace : « nom (identifiant) », ou l'identifiant seul si le nom est inconnu."""
    if nom:
        return f"{nom} ({identifiant})"
    return identifiant


def details_de_modification(donnees, champs_avec_valeur: set[str]) -> dict[str, Any]:
    """
    Détails d'une trace de modification.

    Donne les noms de tous les champs modifiés, et la valeur des seuls champs courts et sans donnée
    personnelle (dates, statut, durée...). Les textes libres (description...) ne sont jamais recopiés
    dans les journaux, conservés 6 mois.

    Args:
        donnees: modèle Pydantic de la requête de modification
        champs_avec_valeur: champs dont la nouvelle valeur peut figurer dans la trace
    """
    modifies = donnees.model_dump(exclude_unset=True)
    details: dict[str, Any] = {"fields_changed": ",".join(modifies)}
    for champ, valeur in modifies.items():
        if champ not in champs_avec_valeur:
            continue
        if isinstance(valeur, datetime):
            details[champ] = valeur.isoformat()
        elif isinstance(valeur, list):
            elements = []
            for element in valeur:
                elements.append(str(element))
            details[champ] = ",".join(elements)
        else:
            details[champ] = valeur
    return details


def _en_dict(etat: Any) -> dict | None:
    """Ramène un état (modèle Pydantic ou dict) à un dict comparable."""
    if etat is None:
        return None
    if hasattr(etat, "model_dump"):
        return etat.model_dump()
    return etat


def lire_etat_avant(lecture: Callable[[], Any]) -> dict | None:
    """
    Lit l'état d'une ressource juste avant sa modification, pour la trace d'audit.

    Renvoie None si la lecture échoue : la modification qui suit lèvera elle-même son erreur,
    avec son propre code, et la trace se rabat sur les champs envoyés.
    """
    try:
        return _en_dict(lecture())
    except (HTTPException, AppException):
        return None


def champs_modifies(envoyes: dict, avant: Any, apres: Any) -> str:
    """
    Noms des champs envoyés dont la valeur a réellement changé, séparés par des virgules (« aucun » sinon).

    Un formulaire renvoie souvent tous ses champs : on compare l'état avant et après pour ne garder
    que les vrais changements. Sans état avant, tous les champs envoyés sont gardés. Un champ absent
    des deux états (donnée non renvoyée par la lecture) compte comme modifié s'il a une valeur.
    """
    avant = _en_dict(avant)
    apres = _en_dict(apres) or {}
    champs = []
    for cle, valeur in envoyes.items():
        if avant is None:
            champs.append(cle)
        elif cle in avant or cle in apres:
            if avant.get(cle) != apres.get(cle):
                champs.append(cle)
        elif valeur is not None:
            champs.append(cle)
    if not champs:
        return "aucun"
    return ",".join(champs)
