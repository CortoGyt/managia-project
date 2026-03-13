from app.connector.connectorBDD import MongoAccess
from typing import List, Dict, Any

class UsageCRUD:
    def __init__(self):
        self.db = MongoAccess().db # Accès à ta database globale

    def _get_all_users_emails(self) -> List[str]:
        """Get all user emails from the database."""
        users = self.db.users_db.find({}, {"email": 1})
        return [user["email"] for user in users]

    def _get_users_by_organism(self, organism_id: str) -> List[str]:
        """Get all user emails in a specific organism."""
        from bson import ObjectId
        
        # Try to convert to ObjectId in case it's stored that way
        try:
            org_query_id = ObjectId(organism_id)
        except:
            org_query_id = organism_id
        
        users = self.db.users_db.find(
            {"organism_id": {"$in": [org_query_id, organism_id]}},
            {"email": 1}
        )
        return [user["email"] for user in users]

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
            except:
                query_ids.append(mid)
        
        # Get users by their IDs
        users = self.db.users_db.find(
            {"_id": {"$in": query_ids}},
            {"email": 1}
        )
        return [user["email"] for user in users]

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

    def _get_combined_usage(self, user_emails: List[str]) -> List[Dict[str, Any]]:
        """Combine usage data from multiple users across all collections."""
        combined = []
        
        # Build query for multiple emails
        email_query = {"user_email": {"$in": user_emails}} if user_emails else {}
        
        # Fetch from all three collections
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
        
        total_cost = sum(item["cost"] for item in combined)
        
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
        elif any(role in roles for role in ["Formateur", "Formateur-int", "Formateur-ext"]):
            return "group"
        else:
            return "personal"