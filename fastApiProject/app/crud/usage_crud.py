from bson.errors import InvalidId
from app.crud.base_crud import BaseCRUD
from typing import List, Dict, Any, Optional
from datetime import datetime

class UsageCRUD(BaseCRUD):
    def __init__(self):
        super().__init__()
        self.db = self.mongo_access.db # Accès à la database globale

    def _get_all_users_emails(self) -> List[str]:
        """Get all user emails from the database."""
        users = self.db.users_db.find({}, {"email": 1})
        result = []
        for user in users:
            result.append(user["email"])
        return result

    def _get_users_by_organism(self, organism_id: str) -> List[str]:
        """Get all user emails in a specific organism."""
        from bson import ObjectId

        # Try to convert to ObjectId in case it's stored that way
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

    def _get_users_by_group(self, group_id: str) -> List[str]:
        """Get all user emails in a specific group."""
        # First, find the group and get its member IDs
        group = self.db.group_db.find_one({"_id": group_id})
        if not group:
            return []

        member_ids = group.get("membres", [])
        if not member_ids:
            return []

        # Member IDs are stored as strings, convert them to what MongoDB expects
        # They might be ObjectId strings or regular strings depending on how they were stored
        from bson import ObjectId
        query_ids = []
        for mid in member_ids:
            try:
                query_ids.append(ObjectId(mid))
            except (ValueError, InvalidId):
                query_ids.append(mid)

        # Get users by their IDs
        users = self.db.users_db.find(
            {"_id": {"$in": query_ids}},
            {"email": 1}
        )
        result = []
        for user in users:
            result.append(user["email"])
        return result

    def _format_usage_item(self, item: Dict[str, Any], item_type: str) -> Dict[str, Any]:
        """Format a single usage item (prompt, image, or video)."""
        return {
            "id": str(item["_id"]),
            "type": item_type,
            "user_email": item.get("user_email", "unknown"),
            "modelused": item.get("modelused", "unknown"),
            "prompt": item.get("prompt", ""),
            "tokens_in": item.get("tokens_in", 0),
            "tokens_out": item.get("tokens_out", 0) if item_type == "text" else 0,
            "total_tokens": item.get("tokens_in", 0) + (item.get("tokens_out", 0) if item_type == "text" else 0),
            "cost": item.get("cost", 0.0),
            "created_at": item.get("created_at")
        }

    def _get_combined_usage(
        self,
        user_emails: List[str],
        period_start: Optional[datetime] = None,
        period_end: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Combine usage data from multiple users across all collections.

        Optionally filters by a date range (created_at field):
        - period_start: inclusive lower bound (created_at >= period_start)
        - period_end: exclusive upper bound (created_at < period_end)

        Args:
            user_emails: List of user emails to query
            period_start: Optional datetime start (inclusive), None = no lower bound
            period_end: Optional datetime end (exclusive), None = no upper bound

        Returns:
            List of formatted usage items (prompts, images, videos) sorted by date (newest first)
        """
        combined = []

        # Build base email query
        email_query = {"user_email": {"$in": user_emails}} if user_emails else {}

        # Add date range filter if provided
        if period_start or period_end:
            date_filter = {}
            if period_start:
                date_filter["$gte"] = period_start
            if period_end:
                date_filter["$lt"] = period_end
            email_query["created_at"] = date_filter

        # Fetch from all three collections (same query, now with optional date filter)
        prompts = list(self.db.prompt_db.find(email_query))
        images = list(self.db.image_db.find(email_query))
        videos = list(self.db.video_db.find(email_query))

        # Format and combine
        for p in prompts:
            combined.append(self._format_usage_item(p, "text"))

        for i in images:
            combined.append(self._format_usage_item(i, "image"))

        for v in videos:
            combined.append(self._format_usage_item(v, "video"))

        # Sort by date (newest first)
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
                "cost": p.get("cost", 0.0),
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
        Get usage for the current calendar month (1st to 1st).

        Returns the same response shape as get_all_user_usage(), but filtered
        to only include records created in the current calendar month.

        Args:
            email: User's email address

        Returns:
            Dict with total_cost, total_requests, details (for current month only)
        """
        from app.utils.calendar_utils import get_current_calendar_month

        # Get current calendar month boundaries (as dates)
        month_start_date, month_end_date = get_current_calendar_month()

        # Convert dates to datetime at midnight (beginning of day)
        period_start = datetime.combine(month_start_date, datetime.min.time())
        period_end = datetime.combine(month_end_date, datetime.min.time())

        # Fetch combined usage for this month
        combined = self._get_combined_usage([email], period_start, period_end)

        total_cost = 0
        for item in combined:
            total_cost += item["cost"]

        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined
        }

    async def get_usage_by_role_hierarchy(self, current_user_email: str, current_user_roles: List[str], current_user_organism_id: str = None, current_user_group_id: str = None):
        """
        Get usage data based on role hierarchy:
        - SuperAdmin: See all usage from all users
        - Admin: See all usage from users in their organism
        - Formateur: See all usage from users in their group
        - Formé: See only their own usage
        """

        # Determine which user emails to include in the query
        target_emails = []

        if "SuperAdmin" in current_user_roles:
            # SuperAdmin sees all users' usage
            target_emails = self._get_all_users_emails()
        elif "Admin" in current_user_roles:
            # Admin sees all usage from their organism
            if current_user_organism_id:
                target_emails = self._get_users_by_organism(current_user_organism_id)
        elif "Formateur" in current_user_roles or "Formateur-int" in current_user_roles or "Formateur-ext" in current_user_roles:
            # Formateur sees all usage from their group
            if current_user_group_id:
                target_emails = self._get_users_by_group(current_user_group_id)
        else:
            # Formé or other roles: see only their own usage
            target_emails = [current_user_email]

        # Fetch combined usage
        combined = self._get_combined_usage(target_emails)

        total_cost = sum(item["cost"] for item in combined)

        return {
            "total_cost": round(total_cost, 4),
            "total_requests": len(combined),
            "details": combined,
            "access_level": self._get_access_level_description(current_user_roles)
        }

    def _get_access_level_description(self, roles: List[str]) -> str:
        """Get a human-readable description of the access level."""
        if "SuperAdmin" in roles:
            return "all_users"
        elif "Admin" in roles:
            return "organization"
        else:
            has_formateur_role = False
            for role in ["Formateur", "Formateur-int", "Formateur-ext"]:
                if role in roles:
                    has_formateur_role = True
                    break
            if has_formateur_role:
                return "group"
            return "personal"

    def get_hierarchy_options(self, current_user_email: str, current_user_roles: List[str], current_user_organism_id: str = None, current_user_group_id: str = None):
        """
        Get available hierarchy options for the current user to filter usage data.

        Returns different options based on role:
        - SuperAdmin: All organizations, all groups, all users
        - Admin: Their organization, groups in organization, users in organization
        - Formateur: Their group, users in group
        - Formé: Only themselves
        """
        options = {
            "level": self._get_access_level_description(current_user_roles),
            "available_filters": []
        }

        if "SuperAdmin" in current_user_roles:
            # Get all organizations
            orgs = list(self.db["organismes_db"].find({}, {"_id": 1, "nom": 1}))
            orgs_list = [
                {"id": str(org["_id"]), "type": "organization", "name": org.get("nom", "Unknown")}
                for org in orgs
            ]
            options["available_filters"].extend(orgs_list)

            # Get all groups
            groups = list(self.db["group_db"].find({}, {"_id": 1, "nom_identifiant": 1, "organism_id": 1}))
            groups_list = [
                {"id": str(group["_id"]), "type": "group", "name": group.get("nom_identifiant", "Unknown"),
                 "organism_id": str(group.get("organism_id", ""))}
                for group in groups
            ]
            options["available_filters"].extend(groups_list)

            # Get all users with organization info
            users = list(self.db.users_db.find({}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))

            # Build a map of user ID -> groups they belong to
            user_id_to_groups = {}
            all_groups = list(self.db.group_db.find({}, {"_id": 1, "membres": 1}))
            for group in all_groups:
                member_ids = group.get("membres", [])
                for member_id in member_ids:
                    if member_id not in user_id_to_groups:
                        user_id_to_groups[member_id] = []
                    user_id_to_groups[member_id].append(str(group["_id"]))

            users_list = [
                {
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": user_id_to_groups.get(str(user.get("_id")), [])
                }
                for user in users
            ]
            options["available_filters"].extend(users_list)

        elif "Admin" in current_user_roles and current_user_organism_id:
            # Get their organization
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

            # Get all groups in their organization
            groups = list(self.db["group_db"].find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "nom_identifiant": 1}))
            groups_list = [
                {"id": str(group["_id"]), "type": "group", "name": group.get("nom_identifiant", "Unknown")}
                for group in groups
            ]
            options["available_filters"].extend(groups_list)

            # Get all users in their organization
            users = list(self.db["users_db"].find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))

            # Build a map of user ID -> groups they belong to (only in this org)
            user_id_to_groups = {}
            org_groups = list(self.db.group_db.find({"organism_id": {"$in": [org_id, str(current_user_organism_id)]}}, {"_id": 1, "membres": 1}))
            for group in org_groups:
                member_ids = group.get("membres", [])
                for member_id in member_ids:
                    if member_id not in user_id_to_groups:
                        user_id_to_groups[member_id] = []
                    user_id_to_groups[member_id].append(str(group["_id"]))

            users_list = [
                {
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": user_id_to_groups.get(str(user.get("_id")), [])
                }
                for user in users
            ]
            options["available_filters"].extend(users_list)

        elif ("Formateur" in current_user_roles or "Formateur-int" in current_user_roles or "Formateur-ext" in current_user_roles) and current_user_group_id:
            # Get their group
            group = self.db["group_db"].find_one({"_id": current_user_group_id})
            if group:
                options["available_filters"].append({
                    "id": str(group["_id"]),
                    "type": "group",
                    "name": group.get("nom_identifiant", "Unknown")
                })

            # Get all users in their group
            users = self._get_users_by_group(current_user_group_id)
            users_data = list(self.db["users_db"].find({"email": {"$in": users}}, {"_id": 1, "email": 1, "roles": 1, "organism_id": 1}))
            users_list = [
                {
                    "id": user["email"],
                    "type": "user",
                    "name": user.get("email", "Unknown"),
                    "roles": user.get("roles", []),
                    "organism_id": str(user.get("organism_id", "")),
                    "group_ids": [str(current_user_group_id)]
                }
                for user in users_data
            ]
            options["available_filters"].extend(users_list)
        else:
            # Formé: only show themselves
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
        current_user_roles: List[str],
        current_user_organism_id: str = None,
        current_user_group_id: str = None,
        filter_type: str = None,
        filter_id: str = None
    ):
        """
        Get usage data filtered by specific entity (organization, group, or user).

        Validates that the current user has permission to access the requested filter.
        """
        target_emails = []
        display_level = filter_type or self._get_access_level_description(current_user_roles)

        # If no filter specified, use default hierarchy
        if not filter_type or not filter_id:
            if "SuperAdmin" in current_user_roles:
                target_emails = self._get_all_users_emails()
                display_level = "all_users"
            elif "Admin" in current_user_roles and current_user_organism_id:
                target_emails = self._get_users_by_organism(current_user_organism_id)
                display_level = "organization"
            elif "Formateur" in current_user_roles or "Formateur-int" in current_user_roles or "Formateur-ext" in current_user_roles:
                if current_user_group_id:
                    target_emails = self._get_users_by_group(current_user_group_id)
                display_level = "group"
            else:
                target_emails = [current_user_email]
                display_level = "personal"
        else:
            # Handle specific filter based on type
            if filter_type == "organization":
                # Only SuperAdmin and Admin can view organization data
                if "SuperAdmin" in current_user_roles:
                    target_emails = self._get_users_by_organism(filter_id)
                elif "Admin" in current_user_roles and str(current_user_organism_id) == str(filter_id):
                    target_emails = self._get_users_by_organism(filter_id)
                else:
                    target_emails = []
                display_level = "organization"

            elif filter_type == "group":
                # SuperAdmin, Admin (if group in their org), and Formateur (if group is theirs)
                if "SuperAdmin" in current_user_roles:
                    target_emails = self._get_users_by_group(filter_id)
                elif "Admin" in current_user_roles:
                    # Check if group is in admin's organization
                    group = self.db["group_db"].find_one({"_id": filter_id})
                    from bson import ObjectId
                    try:
                        admin_org_id = ObjectId(current_user_organism_id)
                    except (ValueError, InvalidId):
                        admin_org_id = current_user_organism_id

                    if group and str(group.get("organism_id")) == str(admin_org_id):
                        target_emails = self._get_users_by_group(filter_id)
                elif (("Formateur" in current_user_roles or "Formateur-int" in current_user_roles or "Formateur-ext" in current_user_roles)
                      and str(current_user_group_id) == str(filter_id)):
                    target_emails = self._get_users_by_group(filter_id)
                display_level = "group"

            elif filter_type == "user":
                # SuperAdmin and Admin (if user in their org) and Formateur (if user in their group) can view specific user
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
                elif "Formateur" in current_user_roles or "Formateur-int" in current_user_roles or "Formateur-ext" in current_user_roles:
                    # Check if user is in formateur's group
                    group_users = self._get_users_by_group(current_user_group_id)
                    if filter_id in group_users:
                        target_emails = [filter_id]
                elif filter_id == current_user_email:
                    target_emails = [filter_id]
                display_level = "personal"

        # Fetch combined usage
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
