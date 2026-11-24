"""
Test d'intégration : une session clôturée (status « Terminé »)
ne donne plus de droits sur les modèles, même avant sa date de fin prévue.

Avant le correctif, resoudre_droits_modeles ne lisait que start_time et end_time : une session
clôturée à 14 h pour une fin prévue à 18 h gardait ses modèles ouverts jusqu'à 18 h.

Le résolveur est appelé directement sur la vraie base : les tests unitaires simulent find()
et n'appliquent donc pas la requête.
"""

from datetime import datetime, timedelta, timezone

from app.services.model_rights_resolver import resoudre_droits_modeles
from app.tests.conftest import ID_ORG_TEST


def _creer_forme_dans_session(fabrique_utilisateur_en_base, fabrique_groupe_en_base, fabrique_session_en_base, **champs_session):
    """Un Formé membre d'un groupe, et une session en cours de ce groupe qui ouvre gpt-4o-mini."""
    utilisateur = fabrique_utilisateur_en_base()
    groupe = fabrique_groupe_en_base(membres=[str(utilisateur["_id"])])
    maintenant = datetime.now(timezone.utc)
    session = fabrique_session_en_base(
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
        self, mongo_access, fabrique_utilisateur_en_base, fabrique_groupe_en_base, fabrique_session_en_base
    ):
        """Même session : droits tant qu'elle est « En cours », retirés à la clôture, rendus à la réouverture."""
        utilisateur, session = _creer_forme_dans_session(
            fabrique_utilisateur_en_base, fabrique_groupe_en_base, fabrique_session_en_base, status="En cours"
        )
        user_id = str(utilisateur["_id"])

        def droits():
            return resoudre_droits_modeles(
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
        self, mongo_access, fabrique_utilisateur_en_base, fabrique_groupe_en_base, fabrique_session_en_base
    ):
        """Un document sans champ status (ancienne donnée) continue d'ouvrir ses modèles : seul « Terminé » ferme."""
        utilisateur, _ = _creer_forme_dans_session(fabrique_utilisateur_en_base, fabrique_groupe_en_base, fabrique_session_en_base)

        droits = resoudre_droits_modeles(
            user_id=str(utilisateur["_id"]),
            timestamp=datetime.now(timezone.utc),
            db_client=mongo_access.db,
            user_roles=["Formé"],
        )

        assert droits == {"gpt-4o-mini"}
