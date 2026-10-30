"""
Résolveur de droits sur les modèles, Détection de chevauchement et résolution par union

détection des chevauchements et résolution cumulative de l'allocation de modèles.

Met en œuvre une architecture à deux niveaux :
1. Logique pure de chevauchement (testable sans base de données)
2. Enveloppe base de données + résolveur par union (applique le chevauchement aux données réelles)

Règle de chevauchement : deux sessions se chevauchent si start_a <= end_b ET start_b <= end_a
Règle d'union : les droits sont l'ensemble cumulé de model_allocation sur toutes les sessions qui se chevauchent
"""

from datetime import datetime, timezone

from app.core.logger import get_logger
from bson import ObjectId
from bson.errors import InvalidId

logger = get_logger(__name__)


def sessions_overlapping_pure(
    timestamp: datetime,
    sessions: list[dict]
) -> list[dict]:
    """
    Fonction pure : trouve toutes les sessions qui chevauchent un horodatage donné.

    Règle de chevauchement : une session chevauche un horodatage si start_time <= timestamp < end_time
    (sémantique d'intervalle fermé-ouvert : inclut le début, exclut la fin pour la cohérence)

    Args:
        timestamp: Horodatage de la requête (datetime UTC avec fuseau horaire)
        sessions: Liste de dicts de session avec les clés 'start_time' et 'end_time' (depuis MongoDB, UTC avec fuseau horaire)

    Returns:
        Liste des sessions chevauchant l'horodatage (liste vide si aucune)

    Notes:
        - Aucun appel à la base de données
        - Suppose que toutes les sessions ont des start_time et end_time valides (champs requis depuis la phase 1b)
        - Tous les datetime doivent être UTC avec fuseau horaire pour garantir une comparaison cohérente
        - Logique pure uniquement — testable indépendamment en unitaire
    """
    overlapping = []
    for session in sessions:
        start = session.get("start_time")
        end = session.get("end_time")

        if start is None or end is None:
            continue

        # S'assure que tous les datetime sont UTC avec fuseau horaire avant la comparaison
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        # Vérification du chevauchement : l'horodatage est dans [start_time, end_time)
        if start <= timestamp < end:
            overlapping.append(session)

    return overlapping


def resolve_model_rights(
    user_id: str,
    timestamp: datetime,
    db_client,
    user_roles: list[str] | None = None,
    user_org_id: str | None = None,
    sessions_col_name: str = "sessions_db",
    groups_col_name: str = "group_db"
) -> set[str]:
    """
    Résolveur de droits par union : allocation cumulée des modèles sur les sessions qui se chevauchent.

    Déroulement :
    1. Récupère depuis la base les sessions en cours à l'horodatage (filtre sur start_time et end_time),
       en écartant les sessions clôturées (status « Terminé »), même avant leur date de fin prévue
    2. Applique la logique pure de chevauchement sur ces sessions (même règle, vérification finale)
    3. Filtre les sessions chevauchantes selon le rôle de l'utilisateur :
       - Admin/SuperAdmin : filtre par organization_id (contourne l'appartenance au groupe)
       - Formé/Formateur (ou aucun rôle) : filtre par appartenance au groupe
    4. Fait l'union de tous les tableaux model_allocation des sessions correspondantes
    5. Renvoie le résultat sous forme d'ensemble (sans doublon)

    Args:
        user_id: ID MongoDB de l'utilisateur (chaîne)
        timestamp: Horodatage de la requête (datetime naïf)
        db_client: Connexion client MongoDB
        user_roles: Liste optionnelle des rôles de l'utilisateur (ex. : ["Admin", "Formateur"]) — si fournie, active le filtrage par rôle
        user_org_id: ID d'organisme de l'utilisateur, optionnel (chaîne) — requis pour le filtrage Admin
        sessions_col_name: Nom de la collection des sessions (par défaut "sessions_db")
        groups_col_name: Nom de la collection des groupes (par défaut "group_db")

    Returns:
        Set[str] d'ID de modèles. Ensemble vide si :
        - Aucune session ne chevauche
        - L'utilisateur n'est membre d'aucun groupe d'une session chevauchante (utilisateurs non Admin)
        - L'organisme de l'utilisateur ne correspond pas à celui de la session (utilisateurs Admin)
        - Les sessions chevauchantes n'ont pas de model_allocation

    Raises:
        - Erreurs MongoDB si la connexion à la base échoue (à gérer par l'appelant)
    """
    sessions_col = db_client[sessions_col_name]
    groups_col = db_client[groups_col_name]

    # Étape 1 : récupère uniquement les sessions en cours à cet horodatage (start_time <= timestamp < end_time)
    # Une session clôturée (status « Terminé ») ne donne plus de droits, même avant sa date de fin prévue.
    # $ne et non == « En cours » : une session sans statut, ou avec un ancien statut, reste valable.
    try:
        all_sessions = list(
            sessions_col.find(
                {
                    "start_time": {"$lte": timestamp},
                    "end_time": {"$gt": timestamp},
                    "status": {"$ne": "Terminé"},
                }
            )
        )
        logger.debug(f"DEBUG : {len(all_sessions)} session(s) en cours récupérée(s)")
    except Exception:
        logger.exception("Erreur lors de la récupération des sessions pour la résolution des droits")
        raise

    # Étape 2 : applique la logique pure de chevauchement
    overlapping_sessions = sessions_overlapping_pure(timestamp, all_sessions)
    logger.debug(f"DEBUG : après le filtre de chevauchement : {len(overlapping_sessions)} session(s)")

    if not overlapping_sessions:
        logger.debug(
            f"Utilisateur {user_id} : aucune session chevauchante à {timestamp}"
        )
        return set()

    # Étape 3 : filtrage selon le rôle (Admin/SuperAdmin vs appartenance à un groupe)
    user_accessible_sessions = []

    if user_roles and ("Admin" in user_roles or "SuperAdmin" in user_roles):
        # Cas Admin/SuperAdmin : contourne l'appartenance au groupe, utilise la portée au niveau organisme
        logger.debug(f"DEBUG : chemin Admin/SuperAdmin pour l'utilisateur {user_id}")

        for session in overlapping_sessions:
            session_org_id = session.get("organization_id")
            logger.debug(f"DEBUG : vérification de l'organisme pour la session {session.get('session_name')}, organization_id={session_org_id}")

            if "Admin" in user_roles:
                # Admin : doit correspondre à organization_id (normalisation explicite en chaîne)
                if str(session_org_id) != str(user_org_id):
                    logger.debug(f"  Admin {user_id} : org_id ne correspond pas (session={session_org_id!s}, utilisateur={user_org_id!s}), ignoré")
                    continue
                logger.debug(f"  [OK] Admin {user_id} : org_id correspond, ajout de la session")
            else:
                # SuperAdmin : aucun filtre d'organisme
                logger.debug(f"  [OK] SuperAdmin {user_id} : aucun filtre d'organisme, ajout de la session")

            user_accessible_sessions.append(session)
    else:
        # Cas appartenance à un groupe : logique d'origine pour les utilisateurs Formé/Formateur
        logger.debug(f"DEBUG : chemin appartenance à un groupe pour l'utilisateur {user_id}")

        for session in overlapping_sessions:
            # Le formateur d'une session a ses droits, même s'il n'est pas membre du groupe
            if str(session.get("formateur_id")) == user_id:
                logger.debug(f"  [OK] Utilisateur {user_id} formateur de la session {session.get('session_name')}")
                user_accessible_sessions.append(session)
                continue

            group_id = session.get("group_id")
            logger.debug(f"DEBUG : vérification du groupe pour la session {session.get('session_name')}, group_id={group_id}")
            if not group_id:
                logger.debug("  Aucun group_id, ignoré")
                continue

            # Convertit group_id en ObjectId pour la recherche si besoin
            try:
                if isinstance(group_id, str):
                    group_id_obj = ObjectId(group_id)
                else:
                    group_id_obj = group_id
            except (InvalidId, TypeError):
                logger.warning(f"Format de group_id invalide : {group_id}")
                continue

            group = groups_col.find_one({"_id": group_id_obj})
            logger.debug(f"  Groupe trouvé : {group is not None}")
            if not group:
                logger.debug(f"  Groupe {group_id} introuvable, ignoré")
                continue

            # Vérifie que l'utilisateur figure dans membres du groupe
            membres = group.get("membres", [])
            logger.debug(f"  Utilisateur {user_id} dans le groupe ? {user_id in membres} (membres : {membres})")
            if user_id not in membres:
                logger.debug(
                    f"  Utilisateur {user_id} absent du groupe {group_id}, ignoré"
                )
                continue

            logger.debug("  [OK] L'utilisateur EST dans le groupe, ajout de la session")
            user_accessible_sessions.append(session)

    logger.debug(f"DEBUG : après le filtre par rôle : {len(user_accessible_sessions)} session(s)")

    if not user_accessible_sessions:
        logger.debug(
            f"Utilisateur {user_id} : aucune session chevauchante après le filtrage par rôle"
        )
        return set()

    # Étape 4 : union de model_allocation sur toutes les sessions chevauchantes accessibles
    rights_union: set[str] = set()
    for session in user_accessible_sessions:
        model_allocation = session.get("model_allocation", [])
        if model_allocation:
            rights_union.update(model_allocation)
            logger.debug(
                f"Utilisateur {user_id} : ajout de {len(model_allocation)} modèle(s) depuis la session {session.get('_id')}"
            )

    logger.debug(
        f"Utilisateur {user_id} à {timestamp} : {len(rights_union)} droit(s) de modèle unique(s) résolu(s) "
        f"à partir de {len(user_accessible_sessions)} session(s) chevauchante(s)"
    )

    return rights_union
