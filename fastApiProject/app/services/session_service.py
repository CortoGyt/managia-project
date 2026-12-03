from datetime import datetime, timezone

from app.core.exceptions import ValidationException
from app.core.logger import get_logger
from app.crud.preferences_crud import preferences_crud
from app.models.session_model import SessionCreate, SessionDisplay, SessionUpdate
from app.services.base import ServiceBase
from fastapi import HTTPException, status
from pymongo.errors import PyMongoError

logger = get_logger(__name__)


def _en_utc(valeur: datetime | None) -> datetime | None:
    """Attache UTC à un datetime naïf (MongoDB renvoie des datetimes naïfs) pour pouvoir le comparer."""
    if valeur is not None and valeur.tzinfo is None:
        return valeur.replace(tzinfo=timezone.utc)
    return valeur


class SessionService(ServiceBase):
    """

    CHANGEMENTS CRITIQUES :
        - formateur_id : référence à user._id avec le rôle Formateur
        - formateur_name est désormais mis en cache, dérivé côté serveur de formateur_id (jamais soumis par le client)
        - group_id est devenu OBLIGATOIRE (lien unique vers tous les participants)
        - Ajout de la prise en charge des transactions pour l'atomicité
        - Ajout de vérifications d'idempotence (évite les sessions en double)
        - CRUD complet avec validation

        Les écritures utilisent des transactions MongoDB (via le paramètre session) :
        - Dans une transaction, si une étape échoue, toute l'opération est annulée
        - Création, modification et suppression : si MongoDB refuse la transaction (pas de replica set),
          l'opération est rejouée sans transaction, donc sans annulation
        - Clôture (marquer_session_terminee) : transaction sans repli, le mode Replica Set est requis
          (--replSet rs0 dans docker-compose)
    """
    def __init__(self):
        super().__init__()
        self.sessions_col = self.obtenir_collection("sessions_db")
        self.groups_col = self.obtenir_collection("group_db")
        self.users_col = self.obtenir_collection("users_db")

    def creer_session(self, session_data: SessionCreate, current_user=None) -> SessionDisplay:
        """
        Crée une session avec validation et idempotence.

        VALIDATION :
        - formateur_id doit exister dans users_db et avoir le rôle "Formateur"
        - group_id doit exister dans group_db
        - formateur et groupe doivent appartenir à l'organisme de la session (organization_id), sinon 400
        - model_allocation : chaque modèle doit être autorisé pour l'organisme (préférences), sinon 400
        - Idempotence : si une session avec le même session_name + formateur_id + group_id existe déjà, rien n'est créé (avertissement journalisé, réponse 201)

        GESTION DU NOM DU FORMATEUR :
        - Ignore le formateur_name soumis par le client (s'il y en a un)
        - Recherche le véritable enregistrement utilisateur via formateur_id
        - Dérive le nom affiché depuis prenom/nom de l'utilisateur, avec repli sur l'email
        - Stocke le nom dérivé dans la session (cache en lecture seule)

        APPLICATION DE LA PORTÉE PAR ORGANISME :
        - Si current_user est Admin (et non SuperAdmin) : force session.organization_id = current_user.organism_id
        - Si current_user est Formateur (et non Admin/SuperAdmin) : lève une erreur 403 Forbidden (utiliser le clonage de template)
        - Si current_user est SuperAdmin : autorise n'importe quel organization_id venant de session_data

        TRANSACTION :
        - Enveloppé dans une transaction MongoDB pour l'atomicité (avec repli si le replica set est indisponible)
        - Avec transaction, si une validation ou une insertion échoue, tout est annulé ; sans transaction (repli), rien n'est annulé

        Args:
            session_data: modèle SessionCreate (formateur_id requis, formateur_name ignoré)
            current_user: UserDisplay optionnel pour l'application du RBAC

        Returns:
            SessionDisplay avec l'ID de la session créée
        """
        logger.info(f"Création de la session : {session_data.session_name} pour le groupe {session_data.group_id}, formateur {session_data.formateur_id}")

        # APPLICATION DE LA PORTÉE PAR ORGANISME
        if current_user:
            roles = set(current_user.roles or [])

            # Un Formateur ne peut pas créer de session directement
            if "Formateur" in roles and "Admin" not in roles and "SuperAdmin" not in roles:
                logger.warning(
                    f"[creer_session] Accès refusé : Formateur {current_user.email} ne peut pas créer de session directement. "
                    "Doit utiliser POST /session-templates/{template_id}/clone à la place."
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Le rôle Formateur ne peut pas créer de session directement. Utilisez POST /session-templates/{template_id}/clone pour cloner un template."
                )

            # Un Admin ne peut pas créer de session dans un autre organisme
            if "Admin" in roles and "SuperAdmin" not in roles:
                session_data.organization_id = current_user.organism_id
                logger.info(
                    f"Admin {current_user.email} crée une session dans son propre organisme {current_user.organism_id}"
                )

        # VALIDATION DE L'ALLOCATION DE MODÈLE : vérifie par rapport aux préférences de l'organisme
        if session_data.model_allocation:
            allowed_models = preferences_crud.obtenir_modeles_autorises_organisme_sync(session_data.organization_id)

            # Valide que tous les modèles demandés figurent dans allowed_models
            invalid_models = set(session_data.model_allocation) - set(allowed_models)
            if invalid_models:
                logger.warning(
                    f"[creer_session] Modèles invalides pour l'organisme {session_data.organization_id}: {invalid_models}. "
                    f"Autorisés : {allowed_models}"
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Modèle(s) non autorisé(s) pour cet organisme : {', '.join(sorted(invalid_models))}"
                )

            logger.info(f"Allocation de modèle IA validée : {session_data.model_allocation}")

        def _executer_creation_session(session_obj=None):
            """Fonction interne pouvant s'exécuter avec ou sans transaction."""
            # Vérifie que end_time > start_time
            if session_data.end_time <= session_data.start_time:
                raise ValidationException(
                    message=f"Session end time must be after start time. Got start={session_data.start_time}, end={session_data.end_time}",
                    log_details=f"Invalid session times: start_time={session_data.start_time}, end_time={session_data.end_time}"
                )

            # Vérifie que le formateur existe et a le rôle Formateur
            formateur = self.users_col.find_one(
                {"_id": self._analyser_id(session_data.formateur_id, "formateur_id")},
                session=session_obj
            )
            if not formateur:
                raise HTTPException(
                    status_code=404,
                    detail=f"Formateur '{session_data.formateur_id}' introuvable"
                )

            # Vérifie que l'utilisateur a le rôle Formateur
            roles = formateur.get("roles", [])
            if "Formateur" not in roles:
                raise HTTPException(
                    status_code=403,
                    detail=f"L'utilisateur '{session_data.formateur_id}' n'a pas le rôle Formateur. Rôles : {roles}"
                )

            # Dérive formateur_name depuis l'enregistrement utilisateur
            prenom = (formateur.get("prenom") or "").strip()
            nom = (formateur.get("nom") or "").strip()
            email = (formateur.get("email") or "").strip()

            if prenom and nom:
                derived_name = f"{prenom} {nom}"
            elif prenom:
                derived_name = prenom
            elif nom:
                derived_name = nom
            else:
                derived_name = email

            logger.info(f"formateur_name dérivé : {derived_name} depuis l'utilisateur {session_data.formateur_id}")

            # Vérifie que le groupe existe
            group = self.groups_col.find_one(
                {"_id": self._analyser_id(session_data.group_id, "group_id")},
                session=session_obj
            )
            if not group:
                raise HTTPException(
                    status_code=404,
                    detail=f"Groupe '{session_data.group_id}' introuvable"
                )

            # COHÉRENCE D'ORGANISME : le formateur et le groupe doivent appartenir à l'organisme de la session.
            # Sans ce contrôle, l'API acceptait un formateur / un groupe d'un autre organisme (le filtrage
            # n'existait que dans l'interface), ce qui permettait de rattacher des sessions à des données
            # d'un autre organisme.
            session_org = str(session_data.organization_id) if session_data.organization_id else None
            group_org = str(group.get("organism_id")) if group.get("organism_id") else None
            formateur_org = str(formateur.get("organism_id")) if formateur.get("organism_id") else None

            if group_org != session_org:
                logger.warning(
                    f"[creer_session] Groupe {session_data.group_id} (organisme {group_org}) "
                    f"hors de l'organisme de la session ({session_org})"
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Le groupe n'appartient pas à l'organisme de la session"
                )
            if formateur_org != session_org:
                logger.warning(
                    f"[creer_session] Formateur {session_data.formateur_id} (organisme {formateur_org}) "
                    f"hors de l'organisme de la session ({session_org})"
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Le formateur n'appartient pas à l'organisme de la session"
                )

            # Vérification d'idempotence : évite les sessions en double (utilise désormais formateur_id, pas le nom)
            existing = self.sessions_col.find_one(
                {
                    "session_name": session_data.session_name,
                    "formateur_id": session_data.formateur_id,
                    "group_id": session_data.group_id,
                },
                session=session_obj
            )
            if existing:
                logger.warning(
                    f"Session déjà existante (idempotent) : {session_data.session_name} "
                    f"formateur={session_data.formateur_id} groupe={session_data.group_id}"
                )
                return SessionDisplay(**self._serialiser_document(existing, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

            # Crée le document de session
            session_doc = {
                "session_name": session_data.session_name,
                "description": session_data.description,
                "start_time": session_data.start_time,
                "end_time": session_data.end_time,
                "formateur_id": session_data.formateur_id,
                "formateur_name": derived_name,
                "organization_id": session_data.organization_id,
                "group_id": session_data.group_id,
                "model_allocation": session_data.model_allocation,
                "source_template_id": session_data.source_template_id,
                "status": session_data.status,
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }

            result = self.sessions_col.insert_one(session_doc, session=session_obj)
            session_doc["_id"] = str(result.inserted_id)

            logger.info(f"Session créée avec succès : {result.inserted_id}")
            return SessionDisplay(**session_doc)

        try:
            # Essaie d'abord avec une transaction
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _executer_creation_session(session_obj)
        except ValidationException as ve:
            # Convertit ValidationException en HTTPException
            logger.warning(f"Erreur de validation lors de la création de la session : {ve.log_details}")
            raise ve.vers_exception_http()
        except PyMongoError as tx_error:
            # Si la transaction échoue (ex. : pas de replica set), on réessaie sans transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Échec de la transaction, nouvelle tentative sans transaction : {tx_error}")
                try:
                    return _executer_creation_session(None)
                except ValidationException as ve:
                    logger.warning(f"Erreur de validation lors de la création de la session : {ve.log_details}")
                    raise ve.vers_exception_http()
                except HTTPException:
                    raise
                except PyMongoError:
                    logger.exception("Erreur lors de la création de la session (sans transaction)")
                    raise HTTPException(status_code=500, detail="Échec de la création de la session")
            else:
                # Relance l'exception s'il ne s'agit pas d'une erreur de transaction
                if isinstance(tx_error, HTTPException):
                    raise
                logger.exception("Erreur lors de la création de la session")
            raise HTTPException(status_code=500, detail="Échec de la création de la session")

    def _obtenir_requete_sessions_visibles(self, current_user) -> dict:
        """
        Construit un filtre de requête MongoDB selon le rôle, pour la visibilité des sessions.

        Contrôle d'accès selon le rôle :
        - SuperAdmin : voit toutes les sessions (aucun filtre)
        - Admin : ne voit que les sessions de son organization_id
        - Formateur : ne voit que les sessions où formateur_id == current_user.id
        - Formé : ne voit que les sessions dont le group_id figure dans les groupes où l'utilisateur est dans membres

        Args:
            current_user: objet UserDisplay avec roles, id, organism_id

        Returns:
            Dict de requête MongoDB (vide = sans restriction, requête précise = filtré)
        """

        roles = current_user.roles or []
        user_id = str(current_user.id)
        org_id = str(current_user.organism_id) if current_user.organism_id else None

        logger.debug(
            f"[_obtenir_requete_sessions_visibles] utilisateur={current_user.email}, rôles={roles}, "
            f"id={user_id}, organisme={org_id}"
        )

        if "SuperAdmin" in roles:
            logger.debug("  → SuperAdmin : aucun filtre (voit tout)")
            return {}

        if "Admin" in roles:
            logger.debug(f"  → Admin : filtre sur organization_id={org_id}")
            return {"organization_id": org_id}

        if "Formateur" in roles:
            logger.debug(f"  → Formateur : filtre sur formateur_id={user_id}")
            return {"formateur_id": user_id}

        if "Formé" in roles:
            # Formé voit les sessions des groupes dont il est membre
            # Récupère tous les groupes où current_user figure dans membres
            groups = list(
                self.groups_col.find(
                    {"membres": {"$in": [user_id]}},
                    {"_id": 1}
                )
            )
            group_ids = []
            for g in groups:
                group_ids.append(str(g["_id"]))
            logger.debug(
                f"  → Formé : filtre sur group_ids (utilisateur dans {len(groups)} groupe(s)) : {group_ids}"
            )
            if not group_ids:
                # Formé dans aucun groupe : la requête vide ne correspond à rien
                return {"_id": {"$exists": False}}
            return {"group_id": {"$in": group_ids}}

        logger.warning(f"  → Rôles inconnus : {roles}, accès refusé (résultat vide)")
        return {"_id": {"$exists": False}}

    def obtenir_session(self, current_user, session_id: str) -> SessionDisplay:
        """
        Récupère une session par son ID, avec vérification de visibilité selon le rôle.

        Renvoie 404 si :
        - La session n'existe pas, OU
        - La session existe mais current_user n'a pas la permission de la voir

        Cela évite toute fuite d'information (pas de distinction 403 / 404).

        Args:
            current_user: objet UserDisplay (inclut roles, id, organism_id)
            session_id: ID MongoDB de la session

        Returns:
            SessionDisplay si visible
            Lève HTTPException(404) si introuvable ou non visible
        """
        obj_id = self._analyser_id(session_id, "session_id")
        roles = current_user.roles or []

        # Construit la requête de visibilité
        visibility_query = self._obtenir_requete_sessions_visibles(current_user)

        # Combine avec le filtre session_id
        query = {"_id": obj_id, **visibility_query}

        logger.info(
            f"[obtenir_session] utilisateur={current_user.email}, rôles={roles}, "
            f"session_id={session_id}, query={query}"
        )

        session = self.sessions_col.find_one(query)
        if not session:
            logger.info("  → Session introuvable ou non visible pour l'utilisateur")
            raise HTTPException(status_code=404, detail="Session introuvable")

        logger.info("  → Session trouvée et visible")
        return SessionDisplay(**self._serialiser_document(session, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

    def obtenir_toutes_les_sessions(
        self, current_user, group_id: str | None = None, status: str | None = None
    ) -> list[SessionDisplay]:
        """
        Récupère les sessions avec visibilité selon le rôle et filtrage optionnel.

        Règles de visibilité selon le rôle de l'utilisateur :
        - SuperAdmin : voit toutes les sessions (les filtres org/formateur sont ignorés)
        - Admin : ne voit que les sessions de son organization_id
        - Formateur : ne voit que les sessions où formateur_id == current_user.id
        - Formé : ne voit que les sessions dont le groupe contient l'utilisateur dans membres

        Paramètres de requête :
        - group_id : filtre supplémentaire (respecte les règles de visibilité)
        - status : filtre supplémentaire (respecte les règles de visibilité)

        Args:
            current_user: objet UserDisplay (inclut roles, id, organism_id)
            group_id: filtre optionnel par group_id
            status: filtre optionnel par statut ("En cours" ou "Terminé")

        Returns:
            Liste d'objets SessionDisplay (filtrés selon la visibilité + paramètres optionnels)
        """
        roles = current_user.roles or []

        logger.info(
            f"[obtenir_toutes_les_sessions] utilisateur={current_user.email}, rôles={roles}, "
            f"group_id={group_id}, status={status}"
        )

        # Part de la requête basée sur la visibilité
        query = self._obtenir_requete_sessions_visibles(current_user)

        # Applique les filtres optionnels
        if group_id:
            query["group_id"] = group_id
        if status:
            query["status"] = status

        logger.debug(f"  → Requête finale : {query}")

        sessions = list(self.sessions_col.find(query))
        logger.info(f"  → {len(sessions)} session(s) renvoyée(s)")

        result = []
        for s in sessions:
            result.append(SessionDisplay(**self._serialiser_document(s, extra_id_fields=["group_id", "organization_id", "formateur_id"])))
        return result

    def mettre_a_jour_session(self, session_id: str, update_data: SessionUpdate, current_user=None) -> SessionDisplay:
        """
        Met à jour les champs d'une session (champs immuables : session_name, group_id, formateur_id, formateur_name, organization_id, model_allocation, source_template_id).

        Met à jour : description, start_time, end_time, status

        Si start_time ou end_time est fourni, la fin doit rester strictement après le début, en tenant compte
        de la date restée en base quand une seule des deux change (sinon 400, avant toute écriture).

        APPLICATION DE LA PORTÉE PAR ORGANISME :
        - SuperAdmin : peut mettre à jour n'importe quelle session
        - Admin : ne peut mettre à jour que les sessions où organization_id == current_user.organism_id (403 sinon)
        - Formateur : ne peut mettre à jour que les sessions où formateur_id == current_user.id (403 sinon)

        TRANSACTION : enveloppé pour l'atomicité, avec repli

        Args:
            session_id: ID MongoDB de la session
            update_data: modèle SessionUpdate avec champs optionnels
            current_user: UserDisplay optionnel pour l'application du RBAC

        Returns:
            SessionDisplay mise à jour
        """
        logger.info(f"Mise à jour de la session : {session_id}")

        obj_id = self._analyser_id(session_id, "session_id")

        # Récupère d'abord la session (pour la vérification de la portée par organisme)
        session = self.sessions_col.find_one({"_id": obj_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session introuvable")

        # VÉRIFICATION DE LA PORTÉE PAR ORGANISME
        if current_user:
            roles = set(current_user.roles or [])

            if "SuperAdmin" not in roles:
                if "Admin" in roles:
                    # Un Admin ne peut mettre à jour que les sessions de son propre organisme
                    if session.get("organization_id") != str(current_user.organism_id):
                        logger.warning(
                            f"[mettre_a_jour_session] Accès refusé : Admin {current_user.email} "
                            f"ne peut pas mettre à jour une session de l'organisme {session.get('organization_id')}"
                        )
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Un Admin ne peut mettre à jour que les sessions de son propre organisme"
                        )

                elif "Formateur" in roles and session.get("formateur_id") != str(current_user.id):
                    # Un Formateur ne peut mettre à jour que ses propres sessions
                    logger.warning(
                        f"[mettre_a_jour_session] Accès refusé : Formateur {current_user.email} "
                        f"ne peut pas mettre à jour une session de {session.get('formateur_id')}"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Un Formateur ne peut mettre à jour que ses propres sessions"
                    )

        # Construit le dict de mise à jour avec uniquement les champs fournis
        update_dict = {}
        if update_data.description is not None:
            update_dict["description"] = update_data.description
        if update_data.start_time is not None:
            update_dict["start_time"] = update_data.start_time
        if update_data.end_time is not None:
            update_dict["end_time"] = update_data.end_time
        if update_data.status is not None:
            update_dict["status"] = update_data.status

        if not update_dict:
            # Aucun champ à mettre à jour
            session = self.sessions_col.find_one({"_id": obj_id})
            if not session:
                raise HTTPException(status_code=404, detail="Session introuvable")
            return SessionDisplay(**self._serialiser_document(session, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

        # Contrôle « fin strictement après début » sur les dates effectives (nouvelle valeur, sinon valeur stockée),
        # avant toute écriture : sans cela, la réponse SessionDisplay échoue en 500 après l'écriture.
        if "start_time" in update_dict or "end_time" in update_dict:
            debut = _en_utc(update_dict.get("start_time", session.get("start_time")))
            fin = _en_utc(update_dict.get("end_time", session.get("end_time")))
            if debut is not None and fin is not None and fin <= debut:
                raise ValidationException(
                    message="La fin de la session doit être strictement après son début.",
                    log_details=f"Dates de session incohérentes à la mise à jour : session={session_id}, start_time={debut}, end_time={fin}"
                )

        update_dict["updated_at"] = datetime.now(timezone.utc)

        def _executer_mise_a_jour_session(session_obj=None):
            """Fonction interne pouvant s'exécuter avec ou sans transaction."""
            result = self.sessions_col.find_one_and_update(
                {"_id": obj_id},
                {"$set": update_dict},
                return_document=True,
                session=session_obj
            )

            if not result:
                raise HTTPException(status_code=404, detail="Session introuvable")

            logger.info(f"Session mise à jour : {session_id}")
            return SessionDisplay(**self._serialiser_document(result, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

        try:
            # Essaie d'abord avec une transaction
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _executer_mise_a_jour_session(session_obj)
        except Exception as tx_error:
            # VOLONTAIRE : capture large des exceptions pour le schéma de repli de la transaction
            # Si la transaction échoue (ex. : pas de replica set), on réessaie sans transaction
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Échec de la transaction, nouvelle tentative sans transaction : {tx_error}")
                return _executer_mise_a_jour_session()
            raise

    def resume_pour_audit(self, session_id: str) -> tuple[str | None, str | None]:
        """Nom et organisme d'une session, pour la trace d'audit d'une suppression (sans contrôle de droits)."""
        try:
            obj_id = self._analyser_id(session_id, "session_id")
        except HTTPException:
            return None, None
        session = self.sessions_col.find_one({"_id": obj_id}, {"session_name": 1, "organization_id": 1})
        if not session:
            return None, None
        return session.get("session_name"), session.get("organization_id")

    def supprimer_session(self, session_id: str, current_user=None) -> dict:
        """
        Supprime une session par son ID.

        APPLICATION DE LA PORTÉE PAR ORGANISME :
        - SuperAdmin : peut supprimer n'importe quelle session
        - Admin : ne peut supprimer que les sessions où organization_id == current_user.organism_id
        - Formateur : ne peut supprimer que les sessions où formateur_id == current_user.id

        Transaction : enveloppé pour l'atomicité

        Args:
            session_id: ID MongoDB de la session
            current_user: UserDisplay optionnel pour l'application du RBAC

        Returns:
            Dict de confirmation
        """
        logger.info(f"Suppression de la session : {session_id}")

        obj_id = self._analyser_id(session_id, "session_id")

        # Récupère d'abord la session (pour la vérification de la portée par organisme)
        session = self.sessions_col.find_one({"_id": obj_id})
        if not session:
            raise HTTPException(status_code=404, detail="Session introuvable")

        # VÉRIFICATION DE LA PORTÉE PAR ORGANISME
        if current_user:
            roles = set(current_user.roles or [])

            if "SuperAdmin" not in roles:
                if "Admin" in roles:
                    # Un Admin ne peut supprimer que les sessions de son propre organisme
                    if session.get("organization_id") != str(current_user.organism_id):
                        logger.warning(
                            f"[supprimer_session] Accès refusé : Admin {current_user.email} "
                            f"ne peut pas supprimer une session de l'organisme {session.get('organization_id')}"
                        )
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="Un Admin ne peut supprimer que les sessions de son propre organisme"
                        )

                elif "Formateur" in roles and session.get("formateur_id") != str(current_user.id):
                    # Un Formateur ne peut supprimer que ses propres sessions
                    logger.warning(
                        f"[supprimer_session] Accès refusé : Formateur {current_user.email} "
                        f"ne peut pas supprimer une session de {session.get('formateur_id')}"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Un Formateur ne peut supprimer que ses propres sessions"
                    )

        def _executer_suppression_session(session_obj=None):
            """Fonction interne pouvant s'exécuter avec ou sans transaction."""
            result = self.sessions_col.delete_one({"_id": obj_id}, session=session_obj)

            if result.deleted_count == 0:
                raise HTTPException(status_code=404, detail="Session introuvable")

            logger.info(f"Session supprimée : {session_id}")
            return {"message": f"Session {session_id} deleted successfully"}

        try:
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                return _executer_suppression_session(session_obj)

        except HTTPException:
            raise
        except Exception as tx_error:
            # Si la transaction échoue (ex. : pas de replica set), on réessaie sans transaction.
            if "transaction" in str(tx_error).lower() or "replica set" in str(tx_error).lower():
                logger.warning(f"Échec de la transaction, nouvelle tentative sans transaction : {tx_error}")
                return _executer_suppression_session()
            if isinstance(tx_error, PyMongoError):
                logger.exception(f"Erreur lors de la suppression de la session {session_id}")
                raise HTTPException(status_code=500, detail="Échec de la suppression de la session")
            raise

    def marquer_session_terminee(self, session_id: str, current_user) -> SessionDisplay:
        """
        Marque une session comme terminée (status = "Terminé").

        Portée : SuperAdmin toutes les sessions, Admin celles de son organisme,
        Formateur les siennes. Hors portée : 404.

        Idempotence : si déjà terminée, renvoie la même session.

        Transaction : exécutée dans une transaction, sans repli (le mode Replica Set est requis)

        Args:
            session_id: ID MongoDB de la session
            current_user: UserDisplay de l'appelant

        Returns:
            SessionDisplay mise à jour
        """
        logger.info(f"Clôture de la session : {session_id}")

        obj_id = self._analyser_id(session_id, "session_id")

        try:
            with self.client.start_session() as session_obj, session_obj.start_transaction():
                result = self.sessions_col.find_one_and_update(
                    {"_id": obj_id, **self._obtenir_requete_sessions_visibles(current_user)},
                    {
                        "$set": {
                            "status": "Terminé",
                            "updated_at": datetime.now(timezone.utc),
                        }
                    },
                    return_document=True,
                    session=session_obj
                )

                if not result:
                    raise HTTPException(status_code=404, detail="Session introuvable")

                logger.info(f"Session clôturée : {session_id}")
                return SessionDisplay(**self._serialiser_document(result, extra_id_fields=["group_id", "organization_id", "formateur_id"]))

        except HTTPException:
            raise
        except PyMongoError:
            logger.exception(f"Erreur lors de la clôture de la session {session_id}")
            raise HTTPException(status_code=500, detail="Échec de la clôture de la session")
