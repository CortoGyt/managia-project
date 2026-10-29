from bson import ObjectId
from bson.errors import InvalidId


def filtre_groupes_du_formateur(sessions_col, formateur_id: str) -> dict:
    """
    Filtre `group_db` des groupes d'un Formateur : ceux dont il est membre OU ceux de ses sessions.

    Règle commune à la visibilité des groupes, à celle des utilisateurs et à la consommation.
    NE s'applique PAS à la gestion (modification/suppression) : la gestion suit une règle plus
    stricte, membre direct uniquement (`_shares_group_with` dans `user_service.py`), volontairement
    distincte (voir H1 de l'audit du 29/10/2026).
    L'accès via une session est permanent, quel que soit son statut (En cours ou Terminé).
    """
    ids_sessions = []
    for session in sessions_col.find({"formateur_id": formateur_id}, {"group_id": 1}):
        group_id = session.get("group_id")
        if not group_id:
            continue
        try:
            ids_sessions.append(ObjectId(group_id))
        except (InvalidId, TypeError):
            continue
    return {"$or": [{"membres": formateur_id}, {"_id": {"$in": ids_sessions}}]}
