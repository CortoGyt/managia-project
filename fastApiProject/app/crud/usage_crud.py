from datetime import datetime
from typing import Any

from app.crud.base_crud import BaseCRUD
from bson.errors import InvalidId


def cout_du_document(document: dict[str, Any]) -> float:
    """
    Renvoie le coût d'un document de consommation (prompt, comparaison, image ou vidéo).

    Un prompt, une image ou une vidéo porte son coût dans « cost ». Une comparaison, stockée dans
    la même collection que les prompts, le porte dans « total_cost » (somme des deux modèles appelés) :
    sans cette lecture, son coût comptait pour 0 dans le plafond mensuel et dans les statistiques.
    """
    cout = document.get("cost")
    if cout is None:
        cout = document.get("total_cost")
    if cout is None:
        return 0.0
    return cout


class UsageCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.db # Accès à la database globale

    def _get_all_users_emails(self) -> list[str]:
        """Récupère tous les emails des utilisateurs de la base de données."""
        users = self.db.users_db.find({}, {"email": 1})
        result = []
        for user in users:
            result.append(user["email"])
        return result

    def _get_users_by_organism(self, organism_id: str) -> list[str]:
        """Récupère tous les emails des utilisateurs d'un organisme donné."""
        from bson import ObjectId

        # Tente de convertir en ObjectId au cas où il serait stocké ainsi
        try:
            org_query_id = ObjectId(organism_id)
        except (ValueError, InvalidId):
            org_query_id = organism_id

        users = self.db.users_db.find(
            {"organism_id": {"$in": [org_query_id, organism_id]}},
            {"email": 1}
        )
        result = []
        for user in users:
            result.append(user["email"])
        return result

    def _get_users_by_group(self, group_id: str) -> list[str]:
        """Récupère tous les emails des utilisateurs d'un groupe donné."""
        # D'abord, trouve le groupe et récupère les ID de ses membres
        group = self.db.group_db.find_one({"_id": group_id})
        if not group:
            return []

        member_ids = group.get("membres", [])
        if not member_ids:
            return []

        # Les ID des membres sont stockés sous forme de chaînes, on les convertit dans le format attendu par MongoDB
        # Ce sont soit des chaînes ObjectId, soit des chaînes classiques, selon leur mode de stockage
        from bson import ObjectId
        query_ids = []
        for mid in member_ids:
            try:
                query_ids.append(ObjectId(mid))
            except (ValueError, InvalidId):
                query_ids.append(mid)

        # Récupère les utilisateurs par leurs ID
        users = self.db.users_db.find(
            {"_id": {"$in": query_ids}},
            {"email": 1}
        )
        result = []
        for user in users:
            result.append(user["email"])
        return result

    def _format_usage_item(self, item: dict[str, Any], item_type: str) -> dict[str, Any]:
        """Formate un élément de consommation (requête, image ou vidéo)."""
        return {
            "id": str(item["_id"]),
            "type": item_type,
            "user_email": item.get("user_email", "unknown"),
            "modelused": item.get("modelused", "unknown"),
            "prompt": item.get("prompt", ""),
            "tokens_in": item.get("tokens_in", 0),
            "tokens_out": item.get("tokens_out", 0) if item_type == "text" else 0,
            "total_tokens": item.get("tokens_in", 0) + (item.get("tokens_out", 0) if item_type == "text" else 0),
            "cost": cout_du_document(item),
            "created_at": item.get("created_at")
        }

    def _get_combined_usage(
        self,
        user_emails: list[str],
        period_start: datetime | None = None,
        period_end: datetime | None = None
    ) -> list[dict[str, Any]]:
        """
        Combine les données de consommation de plusieurs utilisateurs sur toutes les collections.

        Filtre éventuellement par plage de dates (champ created_at) :
        - period_start : borne inférieure incluse (created_at >= period_start)
        - period_end : borne supérieure exclue (created_at < period_end)

        Args:
            user_emails: Liste des emails d'utilisateurs à interroger
            period_start: Date de début optionnelle (incluse), None = aucune borne inférieure
            period_end: Date de fin optionnelle (exclue), None = aucune borne supérieure

        Returns:
            Liste des éléments de consommation formatés (requêtes, images, vidéos) triés par date (plus récents en premier)
        """
        combined = []

        # Construit la requête de base sur les emails
        email_query = {"user_email": {"$in": user_emails}} if user_emails else {}

        # Ajoute le filtre de plage de dates si fourni
        if period_start or period_end:
            date_filter = {}
            if period_start:
                date_filter["$gte"] = period_start
            if period_end:
                date_filter["$lt"] = period_end
            email_query["created_at"] = date_filter

        # Récupère depuis les trois collections (même requête, avec filtre de dates optionnel)
        prompts = list(self.db.prompt_db.find(email_query))
        images = list(self.db.image_db.find(email_query))
        videos = list(self.db.video_db.find(email_query))

        # Formate et combine
        for p in prompts:
            combined.append(self._format_usage_item(p, "text"))

        for i in images:
            combined.append(self._format_usage_item(i, "image"))

        for v in videos:
            combined.append(self._format_usage_item(v, "video"))

        # Trie par date (plus récentes en premier)
        combined.sort(key=lambda x: x["created_at"], reverse=True)
        return combined

    async def get_all_user_usage(self, email: str):
        # 1. Récupérer les données des 3 collections
        prompts = list(self.db.prompt_db.find({"user_email": email}))
        images = list(self.db.image_db.find({"user_email": email}))
        videos = list(self.db.video_db.find({"user_email": email}))

        combined = []

        # Mapper les prompts (Texte)
        for p in prompts:
            combined.append({
                "id": str(p["_id"]),
                "type": "text",
                "modelused": p.get("modelused", "unknown"),
                "prompt": p.get("prompt", ""),
                "tokens_in": p.get("tokens_in", 0),
                "tokens_out": p.get("tokens_out", 0),
                "total_tokens": p.get("tokens_in", 0) + p.get("tokens_out", 0),
                "cost": cout_du_document(p),
                "created_at": p.get("created_at")
            })

        # Mapper les images
        for i in images:
            combined.append({
                "id": str(i["_id"]),
                "type": "image",
                "modelused": i.get("modelused", "unknown"),
                "prompt": i.get("prompt", ""),
                "tokens_in": i.get("tokens_in", 0),
                "tokens_out": 0, # Souvent 0 pour l'image
                "total_tokens": i.get("tokens_in", 0),
                "cost": i.get("cost", 0.0),
                "created_at": i.get("created_at")
            })

        # Mapper les vidéos (même logique)
        for v in videos:
            combined.append({
                "id": str(v["_id"]),
                "type": "video",
                "modelused": v.get("modelused", "unknown"),
                "prompt": v.get("prompt", ""),
                "tokens_in": v.get("tokens_in", 0),
                "tokens_out": 0,
                "total_tokens": v.get("tokens_in", 0),
                "cost": v.get("cost", 0.0),
                "created_at": v.get("created_at")
            })

        # Trier par date la plus récente
        combined.sort(key=lambda x: x["created_at"], reverse=True)

        total_cost = 0
        for item in combined:
            total_cost += item["cost"]

        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined
        }

    async def get_current_month_usage(self, email: str):
        """
        Récupère la consommation du mois calendaire en cours (du 1er au 1er).

        Renvoie la même forme de réponse que get_all_user_usage(), mais filtrée
        pour n'inclure que les enregistrements du mois calendaire en cours.

        Args:
            email: Adresse email de l'utilisateur

        Returns:
            Dict avec total_cost, total_requests, details (pour le mois en cours uniquement)
        """
        from app.utils.calendar_utils import get_current_calendar_month

        # Récupère les bornes du mois calendaire en cours (sous forme de dates)
        month_start_date, month_end_date = get_current_calendar_month()

        # Convertit les dates en datetime à minuit (début de journée)
        period_start = datetime.combine(month_start_date, datetime.min.time())
        period_end = datetime.combine(month_end_date, datetime.min.time())

        # Récupère la consommation combinée pour ce mois
        combined = self._get_combined_usage([email], period_start, period_end)

        total_cost = 0
        for item in combined:
            total_cost += item["cost"]

        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined
        }

    async def get_usage_by_role_hierarchy(self, current_user_email: str, current_user_roles: list[str], current_user_organism_id: str | None = None, current_user_group_id: str | None = None):
        """
        Récupère les données de consommation selon la hiérarchie des rôles :
        - SuperAdmin : voit la consommation de tous les utilisateurs
        - Admin : voit la consommation des utilisateurs de son organisme
        - Formateur : voit la consommation des utilisateurs de son groupe
        - Formé : ne voit que sa propre consommation
        """

        # Détermine quels emails d'utilisateurs inclure dans la requête
        target_emails = []

        if "SuperAdmin" in current_user_roles:
            # Le SuperAdmin voit la consommation de tous les utilisateurs
            target_emails = self._get_all_users_emails()
        elif "Admin" in current_user_roles:
            # L'Admin voit la consommation de son organisme
            if current_user_organism_id:
                target_emails = self._get_users_by_organism(current_user_organism_id)
        elif "Formateur" in current_user_roles:
            # Le Formateur voit la consommation de son groupe
            if current_user_group_id:
                target_emails = self._get_users_by_group(current_user_group_id)
        else:
            # Formé ou autre rôle : ne voit que sa propre consommation
            target_emails = [current_user_email]

        # Récupère la consommation combinée
        combined = self._get_combined_usage(target_emails)

        total_cost = 0
        for item in combined:
            total_cost += item["cost"]

        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined,
            "access_level": self._get_access_level_description(current_user_roles)
        }

    def _get_access_level_description(self, roles: list[str]) -> str:
        """Renvoie une description lisible du niveau d'accès."""
        if "SuperAdmin" in roles:
            return "all_users"
        elif "Admin" in roles:
            return "organization"
        elif "Formateur" in roles:
            return "group"
        return "personal"

    def get_hierarchy_options(self, current_user_email: str, current_user_roles: list[str], current_user_organism_id: str | None = None, current_user_group_id: str | None = None):
        """
        Récupère les options de hiérarchie disponibles pour que l'utilisateur courant filtre les données de consommation.

        Renvoie des options différentes selon le rôle :
        - SuperAdmin : tous les organismes, tous les groupes, tous les utilisateurs
        - Admin : son organisme, les groupes de l'organisme, les utilisateurs de l'organisme
        - Formateur : son groupe, les utilisateurs du groupe
        - Formé : lui-même uniquement
        """
        options = {
            "level": self._get_access_level_description(current_user_roles),
            "available_filters": []
        }

        if "SuperAdmin" in current_user_roles:
            # Récupère tous les organismes
            orgs = list(self.db["organismes_db"].find({}, {"_id": 1, "nom": 1}))
            orgs_list = []
            for org in orgs:
                orgs_list.append({
                    "id": str(org["_id"]),
                    "type": "organization",
                    "name": org.get("nom", "Unknown")
                })
            options["available_filters"].extend(orgs_list)

            # Récupère tous les groupes
            groups = list(self.db["group_db"].find({}, {"_id": 1, "nom_identifiant": 1, "organism_id": 1}))
            groups_list = []
            for group in groups:
                groups_list.append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("nom_identifiant", "Unknown"),
                    "organism_id": str(group.get("organism_id", ""))
                })
            options["available_filters"].extend(groups_list)

            # Récupère tous les utilisateurs avec les infos d'organisme
            users = list(self.db.users_db.find({}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))

            # Construit une table user_id -> groupes d'appartenance
            user_id_to_groups = {}
            all_groups = list(self.db.group_db.find({}, {"_id": 1, "membres": 1}))
            for group in all_groups:
                member_ids = group.get("membres", [])
                for member_id in member_ids:
                    if member_id not in user_id_to_groups:
                        user_id_to_groups[member_id] = []
                    user_id_to_groups[member_id].append(str(group["_id"]))

            users_list = []
            for user in users:
                users_list.append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": user_id_to_groups.get(str(user.get("_id")), [])
                })
            options["available_filters"].extend(users_list)

        elif "Admin" in current_user_roles and current_user_organism_id:
            # Récupère son organisme
            from bson import ObjectId
            try:
                org_id = ObjectId(current_user_organism_id)
            except (ValueError, InvalidId):
                org_id = current_user_organism_id

            org = self.db["organismes_db"].find_one({"_id": org_id})
            if org:
                options["available_filters"].append({
                    "id": str(org["_id"]),
                    "type": "organization",
                    "name": org.get("nom", "Unknown")
                })

            # Récupère tous les groupes de son organisme
            groups = list(self.db["group_db"].find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "nom_identifiant": 1}))
            groups_list = []
            for group in groups:
                groups_list.append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("nom_identifiant", "Unknown")
                })
            options["available_filters"].extend(groups_list)

            # Récupère tous les utilisateurs de son organisme
            users = list(self.db["users_db"].find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))

            # Construit une table user_id -> groupes d'appartenance (dans cet organisme uniquement)
            user_id_to_groups = {}
            org_groups = list(self.db.group_db.find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "membres": 1}))
            for group in org_groups:
                member_ids = group.get("membres", [])
                for member_id in member_ids:
                    if member_id not in user_id_to_groups:
                        user_id_to_groups[member_id] = []
                    user_id_to_groups[member_id].append(str(group["_id"]))

            users_list = []
            for user in users:
                users_list.append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": user_id_to_groups.get(str(user.get("_id")), [])
                })
            options["available_filters"].extend(users_list)

        elif "Formateur" in current_user_roles and current_user_group_id:
            # Récupère son groupe
            group = self.db["group_db"].find_one({"_id": current_user_group_id})
            if group:
                options["available_filters"].append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("nom_identifiant", "Unknown")
                })

            # Récupère tous les utilisateurs de son groupe
            users = self._get_users_by_group(current_user_group_id)
            users_data = list(self.db["users_db"].find({"email": {"$in": users}}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))
            users_list = []
            for user in users_data:
                users_list.append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": [str(current_user_group_id)]
                })
            options["available_filters"].extend(users_list)
        else:
            # Formé : ne montre que lui-même
            user = self.db["users_db"].find_one({"email": current_user_email}, {"_id": 1, "email": 1, "roles": 1})
            if user:
                options["available_filters"].append({
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", [])
                })

        return options

    def get_usage_by_filter(
        self,
        current_user_email: str,
        current_user_roles: list[str],
        current_user_organism_id: str | None = None,
        current_user_group_id: str | None = None,
        filter_type: str | None = None,
        filter_id: str | None = None
    ):
        """
        Récupère les données de consommation filtrées par entité précise (organisme, groupe ou utilisateur).

        Vérifie que l'utilisateur courant a la permission d'accéder au filtre demandé.
        """
        target_emails = []
        display_level = filter_type or self._get_access_level_description(current_user_roles)

        # Si aucun filtre n'est précisé, utilise la hiérarchie par défaut
        if not filter_type or not filter_id:
            if "SuperAdmin" in current_user_roles:
                target_emails = self._get_all_users_emails()
                display_level = "all_users"
            elif "Admin" in current_user_roles and current_user_organism_id:
                target_emails = self._get_users_by_organism(current_user_organism_id)
                display_level = "organization"
            elif "Formateur" in current_user_roles:
                if current_user_group_id:
                    target_emails = self._get_users_by_group(current_user_group_id)
                display_level = "group"
            else:
                target_emails = [current_user_email]
                display_level = "personal"
        else:
            # Traite le filtre précis selon son type
            if filter_type == "organization":
                # Seuls SuperAdmin et Admin peuvent consulter les données d'un organisme
                if "SuperAdmin" in current_user_roles or "Admin" in current_user_roles and str(current_user_organism_id) == str(filter_id):
                    target_emails = self._get_users_by_organism(filter_id)
                else:
                    target_emails = []
                display_level = "organization"

            elif filter_type == "group":
                # SuperAdmin, Admin (si le groupe est dans son organisme), et Formateur (si le groupe est le sien)
                if "SuperAdmin" in current_user_roles:
                    target_emails = self._get_users_by_group(filter_id)
                elif "Admin" in current_user_roles:
                    # Vérifie que le groupe est dans l'organisme de l'admin
                    group = self.db["group_db"].find_one({"_id": filter_id})
                    from bson import ObjectId
                    try:
                        admin_org_id = ObjectId(current_user_organism_id)
                    except (ValueError, InvalidId):
                        admin_org_id = current_user_organism_id

                    if group and str(group.get("organism_id")) == str(admin_org_id):
                        target_emails = self._get_users_by_group(filter_id)
                elif "Formateur" in current_user_roles and str(current_user_group_id) == str(filter_id):
                    target_emails = self._get_users_by_group(filter_id)
                display_level = "group"

            elif filter_type == "user":
                # SuperAdmin, Admin (si l'utilisateur est dans son organisme), et Formateur (si l'utilisateur est dans son groupe) peuvent consulter un utilisateur précis
                if "SuperAdmin" in current_user_roles:
                    target_emails = [filter_id]
                elif "Admin" in current_user_roles:
                    user = self.db["users_db"].find_one({"email": filter_id})
                    from bson import ObjectId
                    try:
                        admin_org_id = ObjectId(current_user_organism_id)
                    except (ValueError, InvalidId):
                        admin_org_id = current_user_organism_id

                    if user and str(user.get("organism_id")) == str(admin_org_id):
                        target_emails = [filter_id]
                elif "Formateur" in current_user_roles:
                    # Vérifie que l'utilisateur est dans le groupe du formateur
                    group_users = self._get_users_by_group(current_user_group_id)
                    if filter_id in group_users:
                        target_emails = [filter_id]
                elif filter_id == current_user_email:
                    target_emails = [filter_id]
                display_level = "personal"

        # Récupère la consommation combinée
        combined = self._get_combined_usage(target_emails)
        total_cost = 0
        for item in combined:
            total_cost += item["cost"]

        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined,
            "access_level": display_level,
            "filtered_by": {
                "type": filter_type,
                "id": filter_id
            } if filter_type and filter_id else None
        }
