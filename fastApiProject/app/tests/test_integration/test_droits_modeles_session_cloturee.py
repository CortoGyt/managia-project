"""
Test d'intégration de H2 (audit du 30/10/2026) : une session clôturée (status « Terminé »)
ne donne plus de droits sur les modèles, même avant sa date de fin prévue.

Avant le correctif, resolve_model_rights ne lisait que start_time et end_time : une session
clôturée à 14 h pour une fin prévue à 18 h gardait ses modèles ouverts jusqu'à 18 h.

Le résolveur est appelé directement sur la vraie base : les tests unitaires simulent find()
et n'appliquent donc pas la requête.
"""

from datetime import datetime, timedelta, timezone

from app.services.model_rights_resolver import resolve_model_rights
from app.tests.conftest import ID_ORG_TEST


def _creer_forme_dans_session(db_user_factory, db_group_factory, db_session_factory, **champs_session):
    """Un Formé membre d'un groupe, et une session en cours de ce groupe qui ouvre gpt-4o-mini."""
    utilisateur = db_user_factory()
    groupe = db_group_factory(membres=[str(utilisateur["_id"])])
    maintenant = datetime.now(timezone.utc)
    session = db_session_factory(
        group_id=groupe["_id"],
        organization_id=ID_ORG_TEST,
        start_time=maintenant - timedelta(hours=2),
        end_time=maintenant + timedelta(hours=2),
        model_allocation=["gpt-4o-mini"],
        **champs_session,
    )
    return utilisateur, session


class TestSessionCloturee:
    def test_session_cloturee_retire_les_droits_puis_les_rend_a_la_reouverture(
        self, mongo_access, db_user_factory, db_group_factory, db_session_factory
    ):
        """Même session : droits tant qu'elle est « En cours », retirés à la clôture, rendus à la réouverture."""
        utilisateur, session = _creer_forme_dans_session(
            db_user_factory, db_group_factory, db_session_factory, status="En cours"
        )
        user_id = str(utilisateur["_id"])

        def droits():
            return resolve_model_rights(
                user_id=user_id,
                timestamp=datetime.now(timezone.utc),
                db_client=mongo_access.db,
                user_roles=["Formé"],
            )

        # 1. Session en cours : le modèle est ouvert
        assert droits() == {"gpt-4o-mini"}

        # 2. Clôture avant la date de fin prévue (end_time est encore dans 2 h) : plus de droits
        mongo_access.sessions_collection.update_one({"_id": session["_id"]}, {"$set": {"status": "Terminé"}})
        assert droits() == set()

        # 3. Réouverture par le menu Statut : les droits reviennent, la fin prévue n'a pas bougé
        mongo_access.sessions_collection.update_one({"_id": session["_id"]}, {"$set": {"status": "En cours"}})
        assert droits() == {"gpt-4o-mini"}

    def test_session_sans_statut_reste_valable(
        self, mongo_access, db_user_factory, db_group_factory, db_session_factory
    ):
        """Un document sans champ status (ancienne donnée) continue d'ouvrir ses modèles : seul « Terminé » ferme."""
        utilisateur, _ = _creer_forme_dans_session(db_user_factory, db_group_factory, db_session_factory)

        droits = resolve_model_rights(
            user_id=str(utilisateur["_id"]),
            timestamp=datetime.now(timezone.utc),
            db_client=mongo_access.db,
            user_roles=["Formé"],
        )

        assert droits == {"gpt-4o-mini"}
