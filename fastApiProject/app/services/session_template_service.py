from datetime import timedelta

from app.core.exceptions import ValidationException
from app.core.logger import get_logger
from app.crud.session_templates_crud import SessionTemplateCRUD
from app.models.session_model import SessionCreate, SessionDisplay
from app.models.session_template_model import (
    CloneSessionTemplateRequest,
    SessionTemplateCreate,
    SessionTemplateDisplay,
    SessionTemplateUpdate,
)
from app.services.session_service import SessionService
from app.utils.groupes_utils import filtre_groupes_du_formateur
from fastapi import HTTPException, status

logger = get_logger(__name__)


class SessionTemplateService:
    """
    Couche de service pour SessionTemplate avec gestion de l'organisation et contrôle d'accès.

    PORTÉE PAR ORGANISME :
    - SuperAdmin : peut accéder/modifier les modèles de n'importe quelle organisation
    - Admin/Formateur : ne peut accéder/modifier que les modèles de sa propre organisation
    - organization_id est IMMUTABLE après la création du modèle
    """

    def __init__(self):
        self.crud = SessionTemplateCRUD()
        self.session_service = SessionService()

    def _obtenir_requete_templates_visibles(self, current_user, requested_org_id: str | None = None) -> dict:
        """
        Construire la requête MongoDB pour les modèles visibles en fonction du rôle de l'utilisateur.

        Avec organization_id nullable :
        - null = modèle global (visible par tous)
        - "org123" = privé pour cette organisation

        Contrôle d'accès :
        - SuperAdmin : peut voir tous les modèles (globaux + toutes les organisations)
        - Admin/Formateur : peut voir les modèles globaux + ceux privés de sa propre organisation

        Args:
            current_user: UserDisplay avec roles et organism_id
            requested_org_id: ID d'organisation optionnel pour filtrer (ignoré pour les non-SuperAdmin)

        Returns:
            dict: MongoDB query

        Raises:
            HTTPException 403 si non autorisé
        """
        roles = current_user.roles or []
        current_org = current_user.organism_id

        logger.info(
            f"[_obtenir_requete_templates_visibles] user: {current_user.email}, roles: {roles}, "
            f"current_org: {current_org}, requested_org: {requested_org_id}"
        )

        if "SuperAdmin" not in roles and "Admin" not in roles and "Formateur" not in roles:
            raise HTTPException(status_code=403, detail="Non autorisé à accéder aux templates de session")

        if "SuperAdmin" in roles:
            # SuperAdmin voit tous les templates
            if requested_org_id:
                # Organisation spécifique : global + privé de cette organisation
                query = {"$or": [{"organization_id": None}, {"organization_id": requested_org_id}]}
                logger.debug(f"  SuperAdmin filtrage par org {requested_org_id}")
            else:
                # Toutes les organisations : retourner tous les templates (globaux + tous les privés)
                query = {}
                logger.debug("  SuperAdmin voit tous les templates")
        else:
            # Admin/Formateur : voir global + leur organisation uniquement
            query = {"$or": [{"organization_id": None}, {"organization_id": current_org}]}
            logger.debug(f"  {roles[0]} voit global + org {current_org}")

        return query

    def creer_template(
        self, template_data: SessionTemplateCreate, current_user
    ) -> SessionTemplateDisplay:
        """
        Créer un nouveau template avec affectation d'organisation basée sur le rôle.

        VALIDATION :
        - L'utilisateur doit avoir le rôle SuperAdmin ou Admin
        - SuperAdmin : peut définir organization_id sur null (global) ou une organisation spécifique
        - Admin : organization_id est forcé à leur propre organisation (ne peut pas créer de template global)

        IMMUTABLE après la création :
        - template_type
        - name
        - organization_id

        Args:
            template_data: SessionTemplateCreate
            current_user: UserDisplay avec roles

        Returns:
            SessionTemplateDisplay avec l'ID du template créé

        Raises:
            HTTPException 403 si l'utilisateur n'est pas autorisé
            ValidationException si la validation échoue
        """
        roles = current_user.roles or []
        if "SuperAdmin" not in roles and "Admin" not in roles:
            raise HTTPException(
                status_code=403,
                detail="Seul SuperAdmin ou Admin peut créer des templates"
            )

        # Applique la portée par organisme : un Admin ne peut pas créer de template global
        if "Admin" in roles and "SuperAdmin" not in roles:
            template_data.organization_id = current_user.organism_id

        logger.info(
            f"Création du template : {template_data.name} pour l'organisme {template_data.organization_id}"
        )

        # Vérifie l'absence de doublon de nom dans l'organisme (les templates null sont uniques globalement)
        existing = self.crud.obtenir_tous_les_templates(
            {
                "name": template_data.name,
                "organization_id": template_data.organization_id,
            }
        )
        if existing:
            raise ValidationException(
                message=f"Un template nommé '{template_data.name}' existe déjà",
                log_details={
                    "template_name": template_data.name,
                    "organization_id": template_data.organization_id,
                    "error_type": "DuplicateTemplateError",
                }
            )

        # Crée le template
        template_doc = self.crud.creer_template(template_data)
        logger.info(f"Template créé: {template_doc.get('_id')}")

        return SessionTemplateDisplay(**template_doc)

    def obtenir_tous_les_templates(
        self, current_user, org_id: str | None = None
    ) -> list[SessionTemplateDisplay]:
        """
        Lister tous les templates visibles (globaux + spécifiques à l'organisation) en respectant le contrôle d'accès.

        Visibility:
        - SuperAdmin : peut voir tous les templates (globaux + privés de n'importe quelle organisation)
        - Admin/Formateur : peut voir les templates globaux + privés de leur organisation uniquement

        Args:
            current_user: UserDisplay avec roles et organism_id
            org_id: ID d'organisation optionnel pour filtrer (ignoré pour les non-SuperAdmin)

        Returns:
            Liste d'objets SessionTemplateDisplay

        Raises:
            HTTPException 403 si non autorisé
        """
        query = self._obtenir_requete_templates_visibles(current_user, org_id)

        logger.info(
            f"[obtenir_tous_les_templates] user: {current_user.email}, "
            f"query: {query}"
        )

        # Récupère
        templates = self.crud.obtenir_tous_les_templates(query)
        logger.info(f"  → {len(templates)} template(s) renvoyé(s)")

        result = []
        for t in templates:
            result.append(SessionTemplateDisplay(**t))
        return result

    def obtenir_template(self, template_id: str, current_user) -> SessionTemplateDisplay:
        """
        Récupérer un template unique avec contrôle d'accès.

        Access control:
        - SuperAdmin : peut lire n'importe quel template (global + privé de n'importe quelle organisation)
        - Admin/Formateur : peut lire les templates globaux + privés de leur organisation uniquement

        Args:
            template_id: ID du template MongoDB
            current_user: UserDisplay

        Returns:
            SessionTemplateDisplay correspondant au template demandé

        Raises:
            HTTPException 403 si l'utilisateur ne peut pas accéder à ce template
            HTTPException 404 si le template n'est pas trouvé
        """
        template = self.crud.obtenir_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template non trouvé")

        # Vérifie la visibilité : les templates globaux sont visibles par tous, les privés uniquement par l'organisation
        template_org = template.get("organization_id")
        current_org = current_user.organism_id
        roles = current_user.roles or []

        if template_org is None:
            # Template global : tout le monde peut lire
            logger.info(f"Template global récupéré: {template_id}")
        elif template_org == current_org or "SuperAdmin" in roles:
            # Template spécifique à l'organisation : seule cette organisation ou SuperAdmin peut lire
            logger.info(f"Template de l'organisation {template_org} récupéré: {template_id}")
        else:
            # Organisation différente, pas SuperAdmin - renvoyer 404 pour ne pas divulguer l'existence
            raise HTTPException(status_code=404, detail="Template non trouvé")

        return SessionTemplateDisplay(**template)

    def mettre_a_jour_template(
        self, template_id: str, template_data: SessionTemplateUpdate, current_user
    ) -> SessionTemplateDisplay:
        """
        Mise à jour du template (mise à jour partielle).

        CHAMPS IMMUTABLES (ne peuvent pas être mis à jour) :
        - name
        - template_type
        - organization_id

        RESTRICTIONS DE MUTATION :
        - SuperAdmin : peut mettre à jour n'importe quel template (global + spécifique à l'organisation)
        - Admin : peut mettre à jour uniquement les templates privés de leur organisation (PAS les globaux)
        - Formateur : ne peut mettre à jour aucun template

        Args:
            template_id: ID du template MongoDB
            template_data: SessionTemplateUpdate
            current_user: UserDisplay

        Returns:
            SessionTemplateDisplay mis à jour

        Raises:
            HTTPException 403 si l'utilisateur n'est pas autorisé à modifier ce template
            HTTPException 404 si le template n'est pas trouvé
        """
        # Récupère le template
        template = self.crud.obtenir_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template non trouvé")

        # Vérifie les permissions de mutation
        roles = current_user.roles or []
        template_org = template.get("organization_id")
        current_org = current_user.organism_id

        if "SuperAdmin" not in roles and "Admin" not in roles:
            raise HTTPException(status_code=403, detail="Seul Admin ou SuperAdmin peut mettre à jour les templates")

        # Admin ne peut pas modifier les templates globaux (organization_id=None)
        if "Admin" in roles and "SuperAdmin" not in roles and template_org is None:
            raise HTTPException(
                status_code=403,
                detail="Admin ne peut pas modifier les templates globaux (réservé aux SuperAdmin)"
            )

        # Admin ne peut modifier que les templates de sa propre organisation
        if "Admin" in roles and "SuperAdmin" not in roles and template_org != current_org:
            raise HTTPException(status_code=404, detail="Template non trouvé")

        logger.info(f"Mise à jour du template : {template_id}")

        # Met à jour
        updated = self.crud.mettre_a_jour_template(template_id, template_data)
        if not updated:
            raise HTTPException(status_code=404, detail="Template non trouvé après mise à jour")

        logger.info(f"Template mis à jour : {template_id}")
        return SessionTemplateDisplay(**updated)

    def resume_pour_audit(self, template_id: str) -> tuple[str | None, str | None]:
        """Nom et organisme d'un template, pour la trace d'audit d'une suppression (sans contrôle de droits)."""
        try:
            template = self.crud.obtenir_template(template_id)
        except HTTPException:
            return None, None
        if not template:
            return None, None
        return template.get("name"), template.get("organization_id")

    def supprimer_template(self, template_id: str, current_user) -> dict:
        """
        Supprimer un template.

        RESTRICTIONS DE SUPPRESSION :
        - SuperAdmin : peut supprimer n'importe quel template (global + spécifique à l'organisation)
        - Admin : peut supprimer uniquement les templates privés de leur organisation (PAS les globaux)
        - Formateur : ne peut supprimer aucun template

        Args:
            template_id: ID du template MongoDB
            current_user: UserDisplay

        Returns:
            dict avec message

        Raises:
            HTTPException 403 si l'utilisateur n'est pas autorisé à supprimer ce template
            HTTPException 404 si le template n'est pas trouvé
        """
        # Récupère le template
        template = self.crud.obtenir_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Template non trouvé")

        # Vérifie les permissions pour la suppression
        roles = current_user.roles or []
        template_org = template.get("organization_id")
        current_org = current_user.organism_id

        if "SuperAdmin" not in roles and "Admin" not in roles:
            raise HTTPException(status_code=403, detail="Seul Admin ou SuperAdmin peut supprimer les templates")

        # Admin ne peut pas supprimer les templates globaux (organization_id=None)
        if "Admin" in roles and "SuperAdmin" not in roles and template_org is None:
            raise HTTPException(
                status_code=403,
                detail="Admin ne peut pas supprimer les templates globaux (réservé au SuperAdmin)"
            )

        # Admin ne peut supprimer que les templates de leur propre organisation
        if "Admin" in roles and "SuperAdmin" not in roles and template_org != current_org:
            raise HTTPException(status_code=404, detail="Template non trouvé")

        logger.info(f"Suppression du template : {template_id}")

        success = self.crud.supprimer_template(template_id)
        if not success:
            raise HTTPException(status_code=404, detail="Template non trouvé")

        logger.info(f"Template supprimé: {template_id}")
        return {"message": f"Template {template_id} supprimé"}

    def cloner_template_dans_session(
        self, template_id: str, clone_request: CloneSessionTemplateRequest, current_user
    ) -> SessionDisplay:
        """
        Cloner un SessionTemplate en une véritable instance de Session.

        DÉROULEMENT :
        1. Récupérer le template avec vérification de visibilité (respecte le périmètre de l'organisation)
        2. Valider que le template existe et est visible par l'utilisateur
        3. Déduire end_time si non fourni (start_time + template.default_duration)
        4. Construire le payload SessionCreate en combinant les champs du template et de la requête
        5. Appeler session_service.creer_session() (réutilise toutes ses validations)
        6. Stocker source_template_id pour la traçabilité

        CONTRÔLE D'ACCÈS:
        - L'utilisateur ne peut cloner que les templates qu'il peut voir (globaux ou privés de son organisation)

        VALIDATION (déléguée à creer_session):
        - formateur_id doit exister et avoir le rôle Formateur
        - group_id doit exister
        - session_name + formateur_id + group_id doit être unique
        - end_time > start_time

        Args:
            template_id: ID MongoDB du template
            clone_request: CloneSessionTemplateRequest (group_id, formateur_id, start_time, end_time, session_name, description)
            current_user: UserDisplay avec roles et organism_id

        Returns:
            SessionDisplay (session nouvellement créée)

        Raises:
            HTTPException 404 si le template n'est pas trouvé ou non visible
            HTTPException 403 si non autorisé à cloner
            HTTPException 400 si la requête de clonage est invalide (d'après la validation de creer_session)
        """
        logger.info(
            f"[cloner_template_dans_session] template_id: {template_id}, "
            f"user: {current_user.email}, group: {clone_request.group_id}, "
            f"formateur: {clone_request.formateur_id}, start_time: {clone_request.start_time}"
        )

        # VÉRIFICATION DU RÔLE : seuls SuperAdmin, Admin, Formateur peuvent cloner les templates
        allowed_roles = {"SuperAdmin", "Admin", "Formateur"}
        user_roles = set(current_user.roles or [])
        if not user_roles.intersection(allowed_roles):
            logger.warning(
                f"[cloner_template_dans_session] Accès refusé pour l'utilisateur {current_user.email} avec les rôles {user_roles}. "
                f"Seuls {allowed_roles} peuvent cloner les templates."
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Accès refusé : seuls les rôles SuperAdmin, Admin et Formateur peuvent cloner les templates.",
            )

        # Un Formateur (sans rôle Admin ni SuperAdmin) ne crée une session que pour lui-même
        if "Formateur" in user_roles and not user_roles.intersection({"Admin", "SuperAdmin"}):
            if str(clone_request.formateur_id) != str(current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Un Formateur ne peut créer une session que pour lui-même.",
                )

            # ... et uniquement pour un groupe qu'il voit (membre ou via l'une de ses sessions)
            sessions = self.session_service
            groupe = sessions.groups_col.find_one(
                {
                    "$and": [
                        {"_id": sessions._analyser_id(clone_request.group_id, "group_id")},
                        filtre_groupes_du_formateur(sessions.sessions_col, str(current_user.id)),
                    ]
                },
                {"_id": 1},
            )
            if not groupe:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Groupe introuvable")

        # Étape 1 : récupérer le template avec vérification de visibilité
        template = self.obtenir_template(template_id, current_user)
        logger.info(f"Template récupéré avec succès : {template_id}")

        # Étape 2 : déduire end_time si non fourni
        if clone_request.end_time is None:
            # ajouter default_duration (en minutes) à start_time
            end_time = clone_request.start_time + timedelta(minutes=template.default_duration)
            logger.info(
                f" end_time dérivé du template.default_duration ({template.default_duration}min): {end_time}"
            )
        else:
            end_time = clone_request.end_time

        # Étape 3 : déterminer session_name (utiliser la requête ou le nom du template)
        session_name = clone_request.session_name or template.name
        logger.info(f"Session name: {session_name}")

        # Étape 4 : déterminer la description (utiliser la requête ou la description du template)
        description = clone_request.description if clone_request.description is not None else template.description

        # Étape 4bis : déterminer l'organisme de la session
        # - Admin / Formateur : leur propre organisme (creer_session vérifie ensuite que le groupe
        #   et le formateur en font partie)
        # - SuperAdmin : n'a pas forcément d'organisme (ou celui d'un organisme de test) ; la session
        #   appartient à l'organisme du groupe choisi
        if "SuperAdmin" in user_roles:
            group_doc = self.session_service.groups_col.find_one(
                {"_id": self.session_service._analyser_id(clone_request.group_id, "group_id")}
            )
            if not group_doc:
                raise HTTPException(status_code=404, detail=f"Groupe '{clone_request.group_id}' introuvable")
            session_org_id = str(group_doc.get("organism_id") or "") or None
        else:
            session_org_id = str(current_user.organism_id) if current_user.organism_id else None

        if not session_org_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Impossible de déterminer l'organisme de la session",
            )

        # Un template privé ne peut être cloné que dans son propre organisme
        # (les templates globaux, organization_id=None, sont clonables partout)
        if template.organization_id and str(template.organization_id) != session_org_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ce template appartient à un autre organisme que celui de la session",
            )

        # Étape 5 : construire le payload SessionCreate
        session_create = SessionCreate(
            session_name=session_name,
            description=description,
            start_time=clone_request.start_time,
            end_time=end_time,
            formateur_id=clone_request.formateur_id,
            group_id=clone_request.group_id,
            organization_id=session_org_id,  # Organisme déterminé ci-dessus (groupe pour SuperAdmin, sinon organisme de l'utilisateur)
            model_allocation=template.model_allocation,  # Copier depuis le template
            source_template_id=str(template.id),  # Stocker la référence pour la traçabilité
            status="En cours",  # Statut par défaut pour les nouvelles sessions
        )

        logger.debug(
            f"Payload SessionCreate construit: session_name={session_create.session_name}, "
            f"start={session_create.start_time}, end={session_create.end_time}"
        )

        # Étape 6 : appeler creer_session (réutilise toutes les validations)
        session = self.session_service.creer_session(session_create)
        logger.info(f"Session créée à partir du clonage du template: {session.id}")

        return session
