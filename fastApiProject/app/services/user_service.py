import os
from datetime import timedelta

from app.auth.oauth2 import creer_token_session
from app.core.exceptions import ResourceNotFoundException
from app.core.logger import get_logger
from app.crud.organismes_crud import OrganismeCRUD
from app.crud.users_crud import UserCRUD
from app.models.users_model import (
    UserCreate,
    UserDisplay,
    UserDisplayEnhanced,
    UserUpdate,
)
from app.services.base import ServiceBase
from app.services.mail_service import construire_chemin_activation, est_mail_active
from app.services.mailer import DryRunMailer
from app.services.mailer.ses import SESMailer
from app.services.organisme_service import OrganismeService
from app.utils.groupes_utils import filtre_groupes_du_formateur
from app.utils.id_utils import vers_object_id
from fastapi import HTTPException
from pydantic import ValidationError

logger = get_logger(__name__)

# Hiérarchie des rôles : indice plus élevé = priorité plus élevée
ROLE_HIERARCHY = {
    "Formé": 0,
    "Formateur": 1,
    "Admin": 2,
    "SuperAdmin": 3
}

# Table de normalisation des rôles (valeurs BDD → valeurs canoniques d'affichage)
ROLE_NORMALIZATION = {
    "superadmin": "SuperAdmin",
    "admin": "Admin",
    "formateur": "Formateur",
    "formé": "Formé",
    "banni": "Banni"
}


class UserService(ServiceBase):
    """Service de gestion des utilisateurs.

    REFACTORISÉ : étend désormais ServiceBase pour un accès MongoDB cohérent.
    """
    def __init__(self):
        super().__init__()
        self.crud = UserCRUD()
        self.organisme_service = OrganismeService()
        # Choisit le fournisseur : SES uniquement si MAIL_ENABLED=true ET identifiants AWS présents,
        # sinon DryRunMailer (simulation). Voir mail_service.est_mail_active.
        if est_mail_active() and os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY") and os.getenv("AWS_REGION"):
            try:
                # Import différé pour éviter boto3 dans les environnements sans envoi de mail

                self.mailer = SESMailer()
            except (ImportError, AttributeError, ModuleNotFoundError):
                self.mailer = DryRunMailer()
        else:
            self.mailer = DryRunMailer()
        self.frontend_base = os.getenv("FRONTEND_BASE_URL", "http://16.192.3.43")

    # --- Private helpers ---

    def _formater_utilisateur(self, user: dict) -> UserDisplay | None:
        """Convertit un document MongoDB brut en UserDisplay (ObjectId → str, normalisation des rôles)."""
        if not user:
            return None

        # Sérialise les ObjectId en chaînes (gère _id, organism_id et group_id)
        user_copy = self._serialiser_document(user, extra_id_fields=["group_id"])

        # Ignore les documents incomplets
        if not user_copy.get("email") or not user_copy.get("hashed_password"):
            logger.warning(f"Document utilisateur incomplet ignoré : {user_copy.get('_id', 'unknown')}")
            return None

        # Normalise les rôles
        if user_copy.get("roles"):
            roles_normalises = []
            for role in user_copy["roles"]:
                if isinstance(role, str):
                    roles_normalises.append(ROLE_NORMALIZATION.get(role.lower(), role))
                else:
                    roles_normalises.append(role)
            user_copy["roles"] = roles_normalises

        try:
            return UserDisplay(**user_copy)
        except (ValueError, TypeError, ValidationError) as e:
            logger.warning(f"Échec de la construction de UserDisplay : {e}")
            return None

    def _formater_plusieurs(self, users: list) -> list[UserDisplay]:
        """Formate une liste de documents MongoDB bruts, en ignorant ceux qui échouent."""
        result = []
        for user in users:
            formatted = self._formater_utilisateur(user)
            if formatted:
                result.append(formatted)
        return result

    def _obtenir_utilisateur_ou_aucun(self, email: str) -> dict | None:
        """Renvoie le dict utilisateur, ou None si l'utilisateur n'existe pas."""
        try:
            return self.crud.obtenir_utilisateur_par_email(email)
        except ResourceNotFoundException:
            return None

    def organisme_de_utilisateur(self, email: str) -> str | None:
        """Organisme d'un utilisateur (None s'il n'existe pas ou n'en a pas), pour renseigner les traces d'audit."""
        cible = self._obtenir_utilisateur_ou_aucun(email)
        organisme = cible.get("organism_id") if cible else None
        return str(organisme) if organisme else None

    # --- Role hierarchy ---

    def verifier_hierarchie_roles(self, current_roles: list[str], target_roles: list[str]):
        """
        Lève une erreur 403 si le rôle maximal de l'utilisateur courant est inférieur
        à celui de l'utilisateur cible.

        - SuperAdmin (3) : gère n'importe quel rôle
        - Admin (2)      : gère Admin (2), Formateur (1), Formé (0)
        - Formateur (1)  : gère Formateur (1), Formé (0)
        - Formé (0)      : ne peut gérer personne
        """
        current_max = -1
        for r in current_roles:
            value = ROLE_HIERARCHY.get(r, -1)
            current_max = max(current_max, value)
        target_max = -1
        for r in target_roles:
            value = ROLE_HIERARCHY.get(r, -1)
            target_max = max(target_max, value)
        if current_max < target_max:
            raise HTTPException(
                status_code=403,
                detail=f"Non autorisé à gérer des utilisateurs avec le(s) rôle(s) : {target_roles}"
            )

    # --- Read operations ---

    def obtenir_utilisateur_par_email(self, email: str) -> UserDisplay:
        user = self.crud.obtenir_utilisateur_par_email(email)
        return self._formater_utilisateur(user)

    def _utilisateurs_du_formateur(self, current_user_obj: dict, all_users: list[dict]) -> list[dict]:
        """
        Utilisateurs visibles par un Formateur : lui-même et les membres de TOUS ses groupes,
        qu'il en soit membre ou formateur d'une session (hors SuperAdmin et Admin, hors autres organismes).

        Un Formateur sans groupe ne voit que lui-même (pas d'erreur).
        """
        formateur_id = str(current_user_obj.get("_id", ""))
        organisme = current_user_obj.get("organism_id")
        organisme = str(organisme) if organisme else None

        visibles = {formateur_id}
        filtre_groupes = filtre_groupes_du_formateur(self.obtenir_collection("sessions_db"), formateur_id)
        for groupe in self.obtenir_collection("group_db").find(filtre_groupes):
            for membre in groupe.get("membres", []):
                visibles.add(str(membre))

        filtered = []
        for u in all_users:
            identifiant = str(u.get("_id", ""))
            if identifiant not in visibles:
                continue
            roles_cible = u.get("roles", [])
            if "SuperAdmin" in roles_cible or "Admin" in roles_cible:
                continue
            if identifiant != formateur_id and (not organisme or str(u.get("organism_id") or "") != organisme):
                continue
            filtered.append(u)
        return filtered

    def obtenir_utilisateurs_accessibles(self, current_user_email: str) -> list[UserDisplay]:
        """
        Renvoie les utilisateurs visibles pour l'utilisateur courant selon son rôle :
        - SuperAdmin  → tous les utilisateurs
        - Admin       → utilisateurs du même organisme (hors SuperAdmin)
        - Formateur   → lui-même et les membres de ses groupes (hors SuperAdmin, hors Admin)
        - Formé       → lui-même uniquement
        """
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        if not current_user_obj:
            raise HTTPException(status_code=404, detail="Utilisateur courant introuvable en base")

        roles = current_user_obj.get("roles", [])
        logger.info(f"[UserService] obtenir_utilisateurs_accessibles pour {current_user_email}, rôles={roles}")

        all_users = self.crud.obtenir_tous_les_utilisateurs()

        if "SuperAdmin" in roles:
            return self._formater_plusieurs(all_users)

        if "Admin" in roles:
            org = current_user_obj.get("organism_id")
            if not org:
                raise HTTPException(status_code=400, detail="L'utilisateur courant n'a aucun organisme")
            filtered = []
            for u in all_users:
                same_org = u.get("organism_id") == org
                not_superadmin = "SuperAdmin" not in u.get("roles", [])
                if same_org and not_superadmin:
                    filtered.append(u)
            return self._formater_plusieurs(filtered)

        if "Formateur" in roles:
            return self._formater_plusieurs(self._utilisateurs_du_formateur(current_user_obj, all_users))

        if "Formé" in roles:
            return self._formater_plusieurs([current_user_obj])

        raise HTTPException(status_code=403, detail="Non autorisé à consulter les utilisateurs")

    def obtenir_utilisateurs_accessibles_enrichis(self, current_user_email: str) -> list['UserDisplayEnhanced']:
        """
        Renvoie les utilisateurs accessibles avec des détails enrichis : nom de l'organisme, noms et ID
        des groupes, et si l'utilisateur courant peut réellement gérer chacun (`can_manage`).

        `can_manage` applique la même règle que `_verifier_permission_gestion` : un Formateur voit
        (règle large, `filtre_groupes_du_formateur` : membre OU session) plus d'utilisateurs qu'il ne
        peut en gérer (règle stricte : membre direct d'un groupe commun, `_partage_un_groupe_avec`). Calculé
        ici pour que le front puisse masquer les actions refusées sans dupliquer la règle.

        OPTIMISÉ : utilise une requête groupée pour les organismes (un seul find() au lieu de N find_one())
        """

        # Utilisateur courant (pour la règle Formateur de can_manage)
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        if not current_user_obj:
            raise HTTPException(status_code=404, detail="Utilisateur courant introuvable en base")
        current_roles = current_user_obj.get("roles", [])
        current_id = str(current_user_obj.get("_id", ""))

        # Récupère les utilisateurs accessibles de base
        accessible_users = self.obtenir_utilisateurs_accessibles(current_user_email)

        # Collections pour les recherches
        organismes_col = self.obtenir_collection("organismes_db")
        group_col = self.obtenir_collection("group_db")

        # Organismes groupés : récupère TOUS les org_ids uniques en UNE requête (au lieu de N find_one())
        org_ids = set()
        for utilisateur in accessible_users:
            if utilisateur.organism_id:
                org_ids.add(utilisateur.organism_id)
        org_map = {}
        if org_ids:
            ids_organismes = []
            for oid in org_ids:
                ids_organismes.append(vers_object_id(oid))
            orgs = organismes_col.find({"_id": {"$in": ids_organismes}})
            for org in orgs:
                org_map[str(org["_id"])] = org.get("nom", "Unknown")

        # Construit les tables : user_id → group_names, user_id → group_ids
        user_groups_map = {}  # user_id (chaîne) → [group_names]
        user_group_ids_map = {}  # user_id (chaîne) → [group_ids]
        for group in group_col.find({}):
            group_name = group.get("name", "Unknown")
            group_id = str(group.get("_id", ""))
            for member_id in group.get("membres", []):
                member_id = str(member_id)
                user_groups_map.setdefault(member_id, []).append(group_name)
                user_group_ids_map.setdefault(member_id, []).append(group_id)

        current_group_ids = set(user_group_ids_map.get(current_id, []))

        # Enrichit chaque utilisateur avec le nom de l'organisme, les groupes et can_manage (recherches en O(1))
        enhanced = []
        for user in accessible_users:
            user_id = str(user.id)
            group_names = user_groups_map.get(user_id, [])
            group_ids = user_group_ids_map.get(user_id, [])

            if "SuperAdmin" in current_roles or "Admin" in current_roles:
                can_manage = True
            elif "Formateur" in current_roles:
                can_manage = user_id == current_id or bool(current_group_ids & set(group_ids))
            else:
                can_manage = user_id == current_id

            # Crée l'utilisateur enrichi avec org_name depuis la table groupée (sans accès base)
            enhanced_user = UserDisplayEnhanced(
                **user.model_dump(by_alias=False),
                organism_name=org_map.get(str(user.organism_id)) if user.organism_id else None,
                group_names=group_names,
                group_ids=group_ids,
                can_manage=can_manage
            )
            enhanced.append(enhanced_user)

        logger.debug(f"obtenir_utilisateurs_accessibles_enrichis : {len(enhanced)} utilisateur(s) renvoyé(s) avec les détails d'organisme et de groupe")
        return enhanced

    def obtenir_utilisateur_courant_enrichi(self, user_email: str) -> UserDisplayEnhanced:
        """
        Récupère un utilisateur unique enrichi avec organism_name et group_names.
        Utilisé par GET /users/me pour fournir un contexte riche sans faire de scan complet.

        Optimisation : Requêtes minimales
        - 1 × find_one() sur users_db (via _obtenir_utilisateur_ou_aucun)
        - 1 × find_one() sur organismes_db (pour org_name)
        - 1 × find() filtrée sur group_db (seulement les groupes contenant cet utilisateur)
        """
        # Récupère l'utilisateur brut (dict MongoDB sérialisé)
        raw_user = self._obtenir_utilisateur_ou_aucun(user_email)
        if not raw_user:
            raise ResourceNotFoundException(
                "User",
                log_details=f"User introuvable par email: {user_email}"
            )

        # Convertit en UserDisplay normalisé (ObjectId → str, rôles normalisés)
        user_display = self._formater_utilisateur(raw_user)
        if not user_display:
            raise ResourceNotFoundException(
                "User",
                log_details=f"Échec du formatage de l'utilisateur: {user_email}"
            )

        # Collections pour enrichissement
        organismes_col = self.obtenir_collection("organismes_db")
        group_col = self.obtenir_collection("group_db")

        # Récupère le nom de l'organisation (si définie)
        org_name = None
        if user_display.organism_id:
            org = organismes_col.find_one({"_id": vers_object_id(user_display.organism_id)})
            if org:
                org_name = org.get("nom", "Unknown Organization")

        # Récupère les noms et ID des groupes contenant cet utilisateur (appartenance directe)
        # Filtre direct sur le tableau members plutôt que scan complet
        group_names = []
        group_ids = []
        user_id_str = str(user_display.id)
        for group in group_col.find({"membres": user_id_str}):
            group_name = group.get("name", "Unknown")
            group_names.append(group_name)
            group_ids.append(str(group.get("_id", "")))

        logger.debug(f"[obtenir_utilisateur_courant_enrichi] User {user_email}: org_name={org_name}, group_count={len(group_names)}")

        # Construit l'utilisateur enrichi
        enhanced_user = UserDisplayEnhanced(
            **user_display.model_dump(by_alias=False),
            organism_name=org_name,
            group_names=group_names,
            group_ids=group_ids
        )

        return enhanced_user

    def obtenir_formateurs_par_organisme(self, current_user: 'UserDisplay', organism_id: str | None = None) -> list[UserDisplay]:
        """
        Récupère tous les utilisateurs ayant le rôle Formateur, filtré éventuellement par organism_id.

        Contrôle d'accès :
        - SuperAdmin : peut interroger n'importe quel organisme (ou tous si organism_id n'est pas précisé)
        - Admin : ne peut interroger que son propre organisme (le paramètre organism_id est ignoré)
        - Formateur : ne peut interroger que son propre organisme (le paramètre organism_id est ignoré)

        Renvoie : liste d'objets UserDisplay avec le rôle Formateur
        """

        roles = current_user.roles or []
        current_org = current_user.organism_id

        logger.info(f"[obtenir_formateurs_par_organisme] utilisateur courant : {current_user.email}, rôles : {roles}, organisme demandé : {organism_id}")

        # Détermine l'organisme sur lequel filtrer
        if "SuperAdmin" in roles:
            # Le SuperAdmin peut accéder à n'importe quel organisme, ou tous si aucun n'est précisé
            target_org = organism_id
            logger.debug(f"  Accès SuperAdmin : target_org = {target_org}")
        elif "Admin" in roles or "Formateur" in roles:
            # Admin et Formateur ne peuvent accéder qu'à leur propre organisme
            target_org = current_org
            if organism_id and organism_id != current_org:
                logger.warning(f"  {roles[0]} {current_user.email} a tenté d'accéder à un autre organisme {organism_id}, utilisation du sien {current_org}")
            logger.debug(f"  Accès {roles[0]} : target_org = {target_org}")
        else:
            raise HTTPException(status_code=403, detail="Non autorisé à consulter les formateurs")

        # Récupère tous les utilisateurs
        all_users = self.crud.obtenir_tous_les_utilisateurs()

        # Filtre : a le rôle Formateur, correspond à target_org (si précisé)
        filtered = []
        for user in all_users:
            has_formateur_role = "Formateur" in user.get("roles", [])
            if not has_formateur_role:
                continue

            # Si target_org est précisé, doit correspondre
            if target_org:
                user_org = user.get("organism_id")
                if user_org != target_org:
                    continue

            formatted_user = self._formater_utilisateur(user)
            if formatted_user:
                filtered.append(formatted_user)

        logger.info(f"  → {len(filtered)} formateur(s) renvoyé(s)")
        return filtered

    # --- Write operations ---

    def creer_utilisateur(self, user_data: UserCreate) -> UserDisplay:
        new_user = self.crud.creer_utilisateur(user_data)
        return self._formater_utilisateur(new_user)

    def mettre_a_jour_utilisateur(self, email: str, user_data: UserUpdate) -> UserDisplay:
        updated = self.crud.mettre_a_jour_utilisateur(email, user_data)
        return self._formater_utilisateur(updated)

    def supprimer_utilisateur(self, user_id: str) -> bool:
        # L'e-mail doit être lu avant la suppression : il sert ensuite à retrouver ses données
        utilisateur = self.crud.obtenir_utilisateur(user_id)
        email = utilisateur.get("email") if utilisateur else None
        supprime = self.crud.supprimer_utilisateur(user_id)
        if supprime:
            self._retirer_des_groupes(user_id)
            if email:
                self._effacer_donnees_personnelles(user_id, email)
        return supprime

    def _effacer_donnees_personnelles(self, user_id: str, email: str) -> None:
        """
        Droit à l'effacement (RGPD) : supprime les données rattachées à l'utilisateur supprimé.

        - prompts, images, vidéos, commentaires : supprimés ;
        - registre de consommation : conservé (comptabilité) mais l'e-mail est pseudonymisé ;
        - sessions : le nom du formateur mis en cache est remplacé par un libellé neutre.

        N'empêche jamais la suppression : l'utilisateur est déjà supprimé, on journalise seulement.
        """
        try:
            for nom in ("prompt_db", "image_db", "video_db", "commentaire_db"):
                self.obtenir_collection(nom).delete_many({"user_email": email})
            self.mongo.consommation_collection.update_many(
                {"user_email": email},
                {"$set": {"user_email": f"supprime-{user_id}@anonyme.invalid"}},
            )
            self.obtenir_collection("sessions_db").update_many(
                {"formateur_id": str(user_id)}, {"$set": {"formateur_name": "Formateur supprimé"}}
            )
        except Exception:
            # Volontaire : l'utilisateur est déjà supprimé, on ne remonte pas d'erreur
            logger.exception(f"Données personnelles de l'utilisateur {user_id} non effacées après suppression")

    def _retirer_des_groupes(self, user_id: str) -> None:
        """
        Retire l'utilisateur supprimé de la liste `membres` de tous ses groupes.

        Sans cela, son identifiant reste dans les groupes (compteurs de membres faussés, id
        orphelins). N'empêche jamais la suppression : en cas d'échec on journalise seulement,
        un id orphelin n'a pas d'effet sur les droits (l'utilisateur n'existe plus).
        """
        try:
            resultat = self.obtenir_collection("group_db").update_many(
                {"membres": str(user_id)}, {"$pull": {"membres": str(user_id)}}
            )
            if resultat.modified_count:
                logger.info(f"Utilisateur {user_id} retiré de {resultat.modified_count} groupe(s) après suppression")
        except Exception:
            # Volontaire : l'utilisateur est déjà supprimé, on ne remonte pas d'erreur
            logger.exception(f"Impossible de retirer l'utilisateur {user_id} des groupes après suppression")

    # --- Managed operations (with permission checks) ---

    def _partage_un_groupe_avec(self, user_id_a: str | None, user_id_b: str | None) -> bool:
        """
        Vrai si les deux utilisateurs sont membres d'au moins un même groupe.

        Depuis la refonte multi-groupes, l'appartenance à un groupe est portée par
        `group_db.membres[]` (liste d'ID utilisateur), et non plus par un champ
        `group_id` direct sur le document utilisateur (ce champ n'existe plus sur
        UserBase/UserCreate/UserDisplay). Même pattern que `obtenir_utilisateurs_accessibles`.
        """
        if not user_id_a or not user_id_b:
            return False
        group_col = self.obtenir_collection("group_db")
        shared = group_col.find_one({"membres": {"$all": [user_id_a, user_id_b]}})
        return shared is not None

    def _verifier_permission_gestion(self, current_user_obj: dict, target: dict, action: str = "manage") -> None:
        """
        Lève une erreur 403 si l'utilisateur courant ne peut pas effectuer l'action sur l'utilisateur cible.
        Effectue des comparaisons sûres au niveau des types : normalise les deux côtés en chaînes avant de comparer les ID.
        target peut avoir : organism_id (ObjectId ou chaîne), _id (utilisateur existant uniquement), roles.
        current_user_obj a : _id, organism_id, roles (déjà sérialisés en chaînes).
        """
        target_roles = target.get("roles", ["Formé"])
        if "SuperAdmin" in target_roles and "SuperAdmin" not in current_user_obj.get("roles", []):
            raise HTTPException(status_code=403, detail=f"Non autorisé à {action} des utilisateurs SuperAdmin")

        if "SuperAdmin" in current_user_obj.get("roles", []):
            return

        if "Admin" in current_user_obj.get("roles", []):
            # Normalise les deux côtés en chaînes pour une comparaison sûre (target peut avoir un ObjectId ou une chaîne)
            target_org = str(target.get("organism_id")) if target.get("organism_id") else None
            current_org = str(current_user_obj.get("organism_id")) if current_user_obj.get("organism_id") else None
            if target_org != current_org:
                raise HTTPException(status_code=403, detail=f"Ne peut {action} que les utilisateurs de votre organisme")
            return

        if "Formateur" in current_user_obj.get("roles", []):
            # 1) Même organisme (comme Admin) : AVANT ce fix, ce contrôle était absent pour
            # Formateur, qui pouvait donc créer/gérer un utilisateur dans n'importe quel
            # organisme en fournissant simplement un organism_id valide dans la requête.
            target_org = str(target.get("organism_id")) if target.get("organism_id") else None
            current_org = str(current_user_obj.get("organism_id")) if current_user_obj.get("organism_id") else None
            if target_org != current_org:
                raise HTTPException(status_code=403, detail=f"Ne peut {action} que les utilisateurs de votre organisme")

            # 2) Même groupe, via group_db.membres. Ne s'applique qu'à un utilisateur
            # EXISTANT (target a un _id) : à la création, le nouvel utilisateur n'appartient
            # encore à aucun groupe (l'ajout à un groupe est une étape séparée via l'API
            # de gestion de groupe), donc la portée organisme ci-dessus suffit.
            target_id = target.get("_id")
            if target_id is not None:
                current_id = current_user_obj.get("_id")
                if not self._partage_un_groupe_avec(str(current_id) if current_id else None, str(target_id)):
                    raise HTTPException(status_code=403, detail=f"Ne peut {action} que les utilisateurs de votre groupe")
            return

        raise HTTPException(status_code=403, detail=f"Non autorisé à {action} des utilisateurs")

    def obtenir_extra_activation(self, email: str, token: str | None = None) -> dict:
        """Champ à ajouter à la réponse API destinée à la personne qui gère l'utilisateur.

        Quand l'envoi de mail est désactivé (MAIL_ENABLED), personne ne reçoit le lien d'activation :
        on le renvoie donc à l'appelant (déjà autorisé à gérer cet utilisateur) pour qu'il le transmette.
        Quand le mail est activé, le lien part uniquement par mail et rien n'est renvoyé.

        `token` : réutilise un token déjà généré (ex. celui envoyé par mail dans la même opération)
        plutôt que d'en émettre un second. Si absent, un nouveau token est généré ici.
        """
        if est_mail_active():
            return {}
        return {"activation_path": construire_chemin_activation(email, token=token)}

    def envoyer_mail_activation(self, email: str) -> dict:
        """Envoie le mail d'activation (simulé si MAIL_ENABLED est désactivé) et renvoie obtenir_extra_activation.

        Un seul token est généré pour cette opération, réutilisé pour le mail et pour le lien
        éventuellement renvoyé à l'appelant (évite deux tokens valides distincts pour la même activation).
        """
        token = self._construire_token_activation(email)
        self.envoyer_mail_reinitialisation_mot_de_passe(email, token=token)
        return self.obtenir_extra_activation(email, token=token)

    def _construire_token_activation(self, email: str) -> str:
        return creer_token_session(
            email=email,
            session_name="password_reset",
            expires_delta=timedelta(days=1),
        )

    def envoyer_mail_reinitialisation_mot_de_passe(self, email: str, token: str | None = None) -> bool:
        """Envoie un email de configuration/réinitialisation du mot de passe via le mailer configuré.

        Renvoie True si l'envoi a réussi, False sinon. L'échec est journalisé, jamais levé : il ne doit pas bloquer l'action appelante.

        `token` : réutilise un token déjà généré au lieu d'en émettre un nouveau (voir `envoyer_mail_activation`).
        """

        try:
            session_token = token or self._construire_token_activation(email)
            frontend = self.frontend_base.rstrip("/")
            reset_link = f"{frontend}/sign-up?session_token={session_token}"

            html = f"""
            <html>
              <body>
                <p>Bonjour,</p>
                <p>Cliquez ici pour configurer votre mot de passe: <a href=\"{reset_link}\">Configurer mon mot de passe</a></p>
                <p>Si vous n'avez pas demandé cette action, ignorez ce message.</p>
              </body>
            </html>
            """

            resp = self.mailer.send_email(to=email, subject="Configurer votre mot de passe - Bienvenue", html=html)
            logger.info(f"[UserService] Email de réinitialisation du mot de passe envoyé à {email}, resp={resp}")
            return True
        except Exception as e:  # noqa: BLE001
            # Capture volontairement large : un échec d'envoi (ex. ClientError de botocore, domaine
            # non vérifié) ne doit jamais bloquer l'action appelante (création d'utilisateur).
            logger.error(f"[UserService] Échec de l'envoi de l'email de réinitialisation à {email} : {e}")
            return False

    def _est_dans_la_liste_des_admins(self, org_id, user_id: str) -> bool:
        """Indique si l'utilisateur figure dans la liste des administrateurs (admin_ids) de cet organisme."""
        org = self.organisme_service.obtenir_organisme(str(org_id)) if org_id else None
        if org is None:
            return False
        return user_id in (org.get("admin_ids") or [])

    def creer_utilisateur_gere(self, current_user_email: str, user_data: UserCreate) -> UserDisplay:
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        if not current_user_obj:
            raise HTTPException(status_code=404, detail="Utilisateur courant introuvable")

        # Convertit les ID chaîne de l'API en ObjectId pour la cohérence interne
        organism_id_obj = vers_object_id(user_data.organism_id) if user_data.organism_id else None

        target_roles = user_data.roles if user_data.roles else ["Formé"]
        if "SuperAdmin" in target_roles and "SuperAdmin" not in current_user_obj.get("roles", []):
            raise HTTPException(status_code=403, detail="Non autorisé à créer des utilisateurs SuperAdmin")

        # Les utilisateurs SuperAdmin n'ont pas besoin d'organisme
        if "SuperAdmin" in target_roles:
            user_data.organism_id = None
            organism_id_obj = None
        elif not organism_id_obj:
            # Tout compte non SuperAdmin a un organisme. Sans organisme fourni : celui du créateur (Admin,
            # Formateur) ; un SuperAdmin n'en a pas, il doit donc toujours le choisir (comme dans le front)
            current_org = current_user_obj.get("organism_id")
            if "SuperAdmin" in current_user_obj.get("roles", []) or not current_org:
                raise HTTPException(status_code=400, detail="L'organisme est obligatoire pour ce rôle")
            organism_id_obj = vers_object_id(current_org)
            user_data.organism_id = str(organism_id_obj)
        else:
            # VALIDATION : vérifie que l'organisme existe réellement en base
            org_crud = OrganismeCRUD()
            org = org_crud.obtenir_organisme(str(organism_id_obj))
            if not org:
                raise HTTPException(
                    status_code=400,
                    detail=f"L'organisme '{organism_id_obj}' n'existe pas. Impossible de créer un utilisateur avec un organisme invalide."
                )

        self._verifier_permission_gestion(
            current_user_obj,
            # Pas de _id : le nouvel utilisateur n'existe pas encore, donc pas de
            # vérification de groupe possible/pertinente à la création (cf. docstring
            # de _verifier_permission_gestion) ; la portée organisme suffit.
            {"organism_id": organism_id_obj, "roles": target_roles},
            "create",
        )
        self.verifier_hierarchie_roles(current_user_obj.get("roles", []), target_roles)

        if self._obtenir_utilisateur_ou_aucun(user_data.email):
            raise HTTPException(status_code=400, detail="L'utilisateur existe déjà")

        new_user = self.crud.creer_utilisateur(user_data)
        # Un Admin rattaché à un organisme figure aussi dans la liste des administrateurs de cet organisme
        if "Admin" in target_roles and organism_id_obj:
            self.organisme_service.ajouter_admin_a_organisme(str(organism_id_obj), str(new_user["_id"]))
        # L'envoi du mail d'activation (si pertinent) est laissé à l'appelant via
        # envoyer_mail_activation, pour qu'un seul token soit généré pour le mail ET le
        # lien éventuellement renvoyé à l'admin (cf. endpoint /management/create).
        return self._formater_utilisateur(new_user)

    def mettre_a_jour_utilisateur_gere(self, current_user_email: str, user_email: str, user_data: UserUpdate) -> UserDisplay:
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        target_user = self._obtenir_utilisateur_ou_aucun(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        # Sur son propre compte : ni désactivation ni changement de rôle (on pourrait se bloquer soi-même)
        if target_user["_id"] == current_user_obj["_id"]:
            if user_data.is_active is False:
                raise HTTPException(status_code=400, detail="Vous ne pouvez pas désactiver votre propre compte")
            roles_actuels = sorted(target_user.get("roles", []))
            if user_data.roles is not None and sorted(user_data.roles) != roles_actuels:
                raise HTTPException(status_code=400, detail="Vous ne pouvez pas modifier votre propre rôle")
        self._verifier_permission_gestion(current_user_obj, target_user, "update")
        self.verifier_hierarchie_roles(current_user_obj.get("roles", []), target_user.get("roles", ["Formé"]))

        # Synchronise admin_ids dans l'organisme si le rôle Admin/SuperAdmin est retiré
        # (organism_id est immuable sur UserUpdate, donc une réaffectation entre organismes
        # n'est pas possible via cette méthode)
        was_admin = "Admin" in target_user.get("roles", []) or "SuperAdmin" in target_user.get("roles", [])

        new_roles = user_data.roles if user_data.roles is not None else target_user.get("roles", [])
        will_be_admin = "Admin" in new_roles or "SuperAdmin" in new_roles

        org_id_cible = target_user.get("organism_id")
        id_cible = str(target_user["_id"])

        # Promotion au rôle Admin : l'organisme doit exister AVANT d'enregistrer le rôle (sinon le rôle serait
        # enregistré puis l'ajout à la liste des admins échouerait)
        devient_admin = "Admin" in new_roles and "Admin" not in target_user.get("roles", [])
        if devient_admin and (
            not org_id_cible or not self.organisme_service.obtenir_organisme(str(org_id_cible))
        ):
            raise HTTPException(
                status_code=409,
                detail="Impossible d'en faire un Admin : ce compte n'est rattaché à aucun organisme existant.",
            )
        try:
            if was_admin and not will_be_admin and self._est_dans_la_liste_des_admins(org_id_cible, id_cible):
                # Retire de la liste des admins (lève ValueError si dernier admin) ; le compte garde son organisme
                self.organisme_service.retirer_admin_de_organisme(
                    str(org_id_cible), id_cible, effacer_organisme_du_compte=False
                )
                logger.info(f"Admin {id_cible} retiré de la liste de l'organisme lors du changement de rôle")
        except ValueError as e:
            # Protection du dernier admin ou erreur de validation → renvoie 409 Conflict
            logger.warning(f"Échec de la synchronisation admin pendant la mise à jour de {user_email} : {e}")
            raise HTTPException(status_code=409, detail=f"Impossible de mettre à jour l'utilisateur : {e!s}")

        utilisateur = self.mettre_a_jour_utilisateur(user_email, user_data)

        # Promotion au rôle Admin : entre dans la liste de son organisme, une fois le rôle enregistré
        if devient_admin and org_id_cible:
            self.organisme_service.ajouter_admin_a_organisme(str(org_id_cible), id_cible)
            logger.info(f"Admin {id_cible} ajouté à la liste de l'organisme lors du changement de rôle")

        return utilisateur

    def supprimer_utilisateur_gere(self, current_user_email: str, user_email: str) -> dict:
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        target_user = self._obtenir_utilisateur_ou_aucun(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        if user_email == current_user_email:
            raise HTTPException(status_code=400, detail="Vous ne pouvez pas supprimer votre propre compte")
        self._verifier_permission_gestion(current_user_obj, target_user, "delete")
        self.verifier_hierarchie_roles(current_user_obj.get("roles", []), target_user.get("roles", ["Formé"]))

        # Synchronise admin_ids dans l'organisme avant la suppression
        was_admin = "Admin" in target_user.get("roles", []) or "SuperAdmin" in target_user.get("roles", [])
        if was_admin:
            org_id = target_user.get("organism_id")
            user_id = str(target_user.get("_id"))
            # Admin orphelin : son organisme a été supprimé (ou il n'en a pas). Il n'y a plus rien à
            # synchroniser ni de dernier admin à protéger, et sans ce cas la suppression restait
            # bloquée à vie par un 409 « Organisme introuvable ».
            org = self.organisme_service.obtenir_organisme(str(org_id)) if org_id else None
            if org is None:
                logger.warning(f"Admin {user_id} sans organisme existant ({org_id}) : suppression sans synchronisation")
            elif user_id not in (org.get("admin_ids") or []):
                logger.info(f"Admin {user_id} absent de la liste de l'organisme {org_id} : suppression sans synchronisation")
            else:
                try:
                    # Lève ValueError si c'est le dernier admin (évite d'orpheliner l'organisme)
                    self.organisme_service.retirer_admin_de_organisme(
                        str(org_id), user_id, effacer_organisme_du_compte=False
                    )
                    logger.info(f"Admin {user_id} retiré de l'organisme {org_id} avant suppression")
                except ValueError as e:
                    # Protection du dernier admin → renvoie 409 Conflict
                    logger.warning(f"Impossible de supprimer l'utilisateur admin {user_email} : {e}")
                    raise HTTPException(status_code=409, detail=f"Impossible de supprimer l'utilisateur : {e!s}")

        success = self.supprimer_utilisateur(str(target_user.get("_id")))
        if not success:
            raise HTTPException(status_code=400, detail="Échec de la suppression de l'utilisateur")
        return {"success": True, "message": f"Utilisateur {user_email} supprimé avec succès"}

    def obtenir_utilisateur_gere(self, current_user_email: str, user_email: str) -> UserDisplay:
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        target_user = self._obtenir_utilisateur_ou_aucun(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        # Son propre compte est toujours lisible
        if "SuperAdmin" not in current_user_obj.get("roles", []) and user_email != current_user_email:
            # Sans organisme, un Admin ou un Formateur ne voit personne d'autre (sinon None == None laisserait
            # lire tous les comptes sans organisme, SuperAdmin compris)
            org_courant = current_user_obj.get("organism_id")
            if "Admin" in current_user_obj.get("roles", []):
                if not org_courant or target_user.get("organism_id") != org_courant:
                    raise HTTPException(status_code=403, detail="Accès refusé")
            elif "Formateur" in current_user_obj.get("roles", []):
                # group_id n'existe plus sur le document utilisateur depuis la refonte
                # multi-groupes (membership portée par group_db.membres[]) : comparer
                # un champ absent des deux côtés valait toujours None == None, donc ce
                # contrôle ne bloquait plus jamais rien. Fix : vérifie l'appartenance
                # réelle à un groupe commun (même pattern que obtenir_utilisateurs_accessibles).
                if not org_courant or target_user.get("organism_id") != org_courant:
                    raise HTTPException(status_code=403, detail="Accès refusé")
                if not self._partage_un_groupe_avec(
                    str(current_user_obj.get("_id")) if current_user_obj.get("_id") else None,
                    str(target_user.get("_id")) if target_user.get("_id") else None,
                ):
                    raise HTTPException(status_code=403, detail="Accès refusé")
            else:
                raise HTTPException(status_code=403, detail="Accès refusé")
        return self._formater_utilisateur(target_user)

    def envoyer_reinitialisation_mot_de_passe_gere(self, current_user_email: str, user_email: str) -> dict:
        current_user_obj = self.crud.obtenir_utilisateur_par_email(current_user_email)
        target_user = self._obtenir_utilisateur_ou_aucun(user_email)
        if not target_user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        self._verifier_permission_gestion(current_user_obj, target_user, "envoyer une réinitialisation de mot de passe à")
        # Autorise le mailer en simulation si aucun fournisseur n'est configuré ; il conservera
        # l'email sortant et renverra une réponse de diagnostic.

        session_token = creer_token_session(
            email=user_email,
            session_name="password_reset",
            expires_delta=timedelta(days=1),
        )
        frontend = self.frontend_base.rstrip("/")
        reset_link = f"{frontend}/sign-up?session_token={session_token}"

        html = f"""
        <html>
          <body>
            <p>Bonjour,</p>
            <p>Cliquez ici pour réinitialiser votre mot de passe: <a href=\"{reset_link}\">Réinitialiser mon mot de passe</a></p>
            <p>Si vous n'avez pas demandé cette action, ignorez ce message.</p>
          </body>
        </html>
        """

        try:
            self.mailer.send_email(to=user_email, subject="Réinitialiser votre mot de passe", html=html)
        except Exception as e:  # noqa: BLE001
            logger.error(f"[UserService] Erreur lors de la requête d'envoi de mail pour {user_email} : {e}")
            if est_mail_active():
                # Envoi réel activé : action explicite d'un admin, l'échec reste remonté (500),
                # quel que soit le type d'erreur du fournisseur (ex. ClientError de botocore).
                raise HTTPException(status_code=500, detail="Échec de l'envoi de l'email")
            # Envoi désactivé : le mail n'est de toute façon pas envoyé. Une écriture impossible
            # du dry-run (ex. droits sur logs/mail_dry_run) ne doit pas empêcher de renvoyer le lien.
            logger.warning(f"[UserService] Dry-run mail impossible pour {user_email}, lien d'activation renvoyé quand même")

        if not est_mail_active():
            # Envoi réel désactivé : l'email a seulement été écrit dans logs/mail_dry_run.
            logger.info(f"[UserService] Envoi de mail désactivé (MAIL_ENABLED) : réinitialisation simulée pour {user_email}")
            return {
                "success": True,
                "simulated": True,
                "activation_path": f"/sign-up?session_token={session_token}",
                "message": f"Envoi de mail désactivé : transmettez le lien d'activation à {user_email} (l'email n'a pas été envoyé).",
            }

        logger.info(f"[UserService] Email de réinitialisation du mot de passe envoyé à {user_email}")
        return {"success": True, "message": f"Email de réinitialisation du mot de passe envoyé à {user_email}"}
