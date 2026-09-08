"""
Model Rights Resolver — Overlap Detection & Union-Based Rights Resolution

Phase 2: Overlap detection and cumulative model allocation resolution.

Implements two-tier architecture:
1. Pure overlap logic (testable without DB)
2. DB-wrapper + union resolver (applies overlap to real data)

Overlap rule: Two sessions overlap if start_a <= end_b AND start_b <= end_a
Union rule: Rights = cumulative set of model_allocation across all overlapping sessions
"""

from datetime import datetime, timezone
from typing import List, Set, Dict, Optional
from bson import ObjectId

from app.core.logger import get_logger

logger = get_logger(__name__)


def sessions_overlapping_pure(
    timestamp: datetime,
    sessions: List[Dict]
) -> List[Dict]:
    """
    Pure function: Find all sessions overlapping a given timestamp.

    Overlap rule: A session overlaps a timestamp if start_time <= timestamp < end_time
    (using closed-open interval semantics: includes start, excludes end for consistency)

    Args:
        timestamp: Query timestamp (timezone-aware UTC datetime)
        sessions: List of session dicts with 'start_time' and 'end_time' keys (from MongoDB, timezone-aware UTC)

    Returns:
        List of sessions overlapping the timestamp (empty list if none)

    Notes:
        - No DB calls
        - Assumes all sessions have valid start_time and end_time (required fields from Phase 1b)
        - All datetimes must be timezone-aware UTC to ensure consistent comparison
        - Pure logic only — independently unit-testable
    """
    overlapping = []
    for session in sessions:
        start = session.get("start_time")
        end = session.get("end_time")

        if start is None or end is None:
            continue

        # Ensure all datetimes are timezone-aware UTC before comparison
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        # Overlap check: timestamp falls within [start_time, end_time)
        if start <= timestamp < end:
            overlapping.append(session)

    return overlapping


def resolve_model_rights(
    user_id: str,
    timestamp: datetime,
    db_client,
    user_roles: Optional[List[str]] = None,
    user_org_id: Optional[str] = None,
    sessions_col_name: str = "sessions_db",
    groups_col_name: str = "group_db"
) -> Set[str]:
    """
    Union-based rights resolver: Cumulative model allocation across overlapping sessions.

    Workflow:
    1. Fetch all sessions from DB (no filter yet)
    2. Apply pure overlap logic to find overlapping sessions
    3. Filter overlapping sessions based on user role:
       - Admin/SuperAdmin: filter by organization_id (bypass group membership)
       - Formé/Formateur (or no role): filter by group membership
    4. Union all model_allocation arrays from matching sessions
    5. Return as set (no duplicates)

    Args:
        user_id: User MongoDB ID (string)
        timestamp: Query timestamp (naive datetime)
        db_client: MongoDB client connection
        user_roles: Optional list of user roles (e.g., ["Admin", "Formateur"]) — if provided, enables role-based filtering
        user_org_id: Optional user organization ID (string) — required for Admin filtering
        sessions_col_name: Collection name for sessions (default "sessions_db")
        groups_col_name: Collection name for groups (default "group_db")

    Returns:
        Set[str] of model IDs. Empty set if:
        - No overlapping sessions exist
        - User is not a member of any overlapping session's group (for non-Admin users)
        - User's organization does not match session organization (for Admin users)
        - Overlapping sessions have no model_allocation

    Raises:
        - MongoDB errors if DB connection fails (caller should handle)
    """
    sessions_col = db_client[sessions_col_name]
    groups_col = db_client[groups_col_name]

    # Step 1: Fetch all sessions
    try:
        all_sessions = list(sessions_col.find({}))
        logger.info(f"DEBUG: Fetched {len(all_sessions)} total sessions")
        for s in all_sessions:
            logger.info(f"  - {s.get('session_name')}: {s.get('start_time')} to {s.get('end_time')}")
    except Exception as e:
        logger.exception(f"Error fetching sessions for rights resolution: {e}")
        raise

    # Step 2: Apply pure overlap logic
    overlapping_sessions = sessions_overlapping_pure(timestamp, all_sessions)
    logger.info(f"DEBUG: After overlap filter: {len(overlapping_sessions)} sessions")

    if not overlapping_sessions:
        logger.info(
            f"User {user_id}: no overlapping sessions at {timestamp}"
        )
        return set()

    # Step 3: Role-based filtering (Admin/SuperAdmin vs group-based)
    user_accessible_sessions = []

    if user_roles and ("Admin" in user_roles or "SuperAdmin" in user_roles):
        # Admin/SuperAdmin path: bypass group membership, use organization-level scope
        logger.info(f"DEBUG: Admin/SuperAdmin path for user {user_id}")

        for session in overlapping_sessions:
            session_org_id = session.get("organization_id")
            logger.info(f"DEBUG: Checking org for session {session.get('session_name')}, organization_id={session_org_id}")

            if "Admin" in user_roles:
                # Admin: must match organization_id (explicit string normalization)
                if str(session_org_id) != str(user_org_id):
                    logger.info(f"  Admin {user_id}: org_id mismatch (session={str(session_org_id)}, user={str(user_org_id)}), skipping")
                    continue
                logger.info(f"  [OK] Admin {user_id}: org_id match, adding session")
            else:
                # SuperAdmin: no organization filter
                logger.info(f"  [OK] SuperAdmin {user_id}: no org filter, adding session")

            user_accessible_sessions.append(session)
    else:
        # Group membership path: original logic for Formé/Formateur users
        logger.info(f"DEBUG: Group membership path for user {user_id}")

        for session in overlapping_sessions:
            group_id = session.get("group_id")
            logger.info(f"DEBUG: Checking group for session {session.get('session_name')}, group_id={group_id}")
            if not group_id:
                logger.info(f"  No group_id, skipping")
                continue

            # Convert group_id to ObjectId for lookup if needed
            try:
                if isinstance(group_id, str):
                    group_id_obj = ObjectId(group_id)
                else:
                    group_id_obj = group_id
            except Exception:
                logger.warning(f"Invalid group_id format: {group_id}")
                continue

            group = groups_col.find_one({"_id": group_id_obj})
            logger.info(f"  Group found: {group is not None}")
            if not group:
                logger.info(f"  Group {group_id} not found, skipping")
                continue

            # Check if user is in group membres
            membres = group.get("membres", [])
            logger.info(f"  User {user_id} in group? {user_id in membres} (membres: {membres})")
            if user_id not in membres:
                logger.info(
                    f"  User {user_id} not in group {group_id}, skipping"
                )
                continue

            logger.info(f"  [OK] User IS in group, adding session")
            user_accessible_sessions.append(session)

    logger.info(f"DEBUG: After role-based filter: {len(user_accessible_sessions)} sessions")

    if not user_accessible_sessions:
        logger.debug(
            f"User {user_id}: no overlapping sessions after role-based filtering"
        )
        return set()

    # Step 4: Union model_allocation across all accessible overlapping sessions
    rights_union: Set[str] = set()
    for session in user_accessible_sessions:
        model_allocation = session.get("model_allocation", [])
        if model_allocation:
            rights_union.update(model_allocation)
            logger.debug(
                f"User {user_id}: Adding {len(model_allocation)} models from session {session.get('_id')}"
            )

    logger.info(
        f"User {user_id} at {timestamp}: resolved {len(rights_union)} unique model rights "
        f"from {len(user_accessible_sessions)} overlapping sessions"
    )

    return rights_union
