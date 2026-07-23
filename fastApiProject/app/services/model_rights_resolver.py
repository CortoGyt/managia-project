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
    sessions_col_name: str = "sessions_db",
    groups_col_name: str = "group_db"
) -> Set[str]:
    """
    Union-based rights resolver: Cumulative model allocation across overlapping sessions.

    Workflow:
    1. Fetch all sessions from DB (no filter yet)
    2. Apply pure overlap logic to find overlapping sessions
    3. Filter overlapping sessions to only those where user is a group member
    4. Union all model_allocation arrays from matching sessions
    5. Return as set (no duplicates)

    Args:
        user_id: User MongoDB ID (string)
        timestamp: Query timestamp (naive datetime)
        db_client: MongoDB client connection
        sessions_col_name: Collection name for sessions (default "sessions_db")
        groups_col_name: Collection name for groups (default "group_db")

    Returns:
        Set[str] of model IDs. Empty set if:
        - No overlapping sessions exist
        - User is not a member of any overlapping session's group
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

    # Step 3: Filter to sessions where user is in the group
    user_accessible_sessions = []
    for session in overlapping_sessions:
        group_id = session.get("group_id")
        logger.info(f"DEBUG: Checking group for session {session.get('session_name')}, group_id={group_id}")
        if not group_id:
            logger.info(f"  No group_id, skipping")
            continue

        # Convert group_id to ObjectId for lookup if needed
        try:
            if isinstance(group_id, str):
                from bson import ObjectId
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
        user_in_group = user_id in membres
        logger.info(f"  User {user_id} in group? {user_in_group} (membres: {membres})")
        if user_id not in membres:
            logger.info(
                f"  User {user_id} not in group {group_id}, skipping"
            )
            continue

        logger.info(f"  ✓ User IS in group, adding session")
        user_accessible_sessions.append(session)

    logger.info(f"DEBUG: After group filter: {len(user_accessible_sessions)} sessions")

    if not user_accessible_sessions:
        logger.debug(
            f"User {user_id}: no overlapping sessions where user is a group member"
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
