/**
 * Group API Service Module
 *
 * Handles all group-related API calls to backend /groups endpoints
 * Service module pattern: no instantiation required, just import and use
 *
 * FEATURES:
 * - Full CRUD for groups
 * - Member management (add, remove, list)
 * - User search for member dropdowns
 * - HttpOnly cookie auth (credentials: include)
 */

import { Group, User, GroupMember, CreateGroupPayload, UpdateGroupPayload } from '@/types/group';

/**
 * Legacy type export for backward compatibility with existing components
 * TODO: Remove once GroupMembers.tsx is rewritten in Phase 3
 */
export type MemberDetails = GroupMember;

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api';
const GROUPS_URL = `${API_BASE_URL}/groups`;
const USERS_URL = `${API_BASE_URL}/users`;

/**
 * Helper: Transform API response from { _id, ... } to { id, ... }
 */
function transformGroupResponse(data: any): Group {
  return {
    id: data._id || data.id,
    name: data.name,
    organism_id: data.organism_id,
    membres: data.membres || [],
    created_at: data.created_at,
    updated_at: data.updated_at,
  };
}

/**
 * Helper: Transform user response
 */
function transformUserResponse(data: any): User {
  return {
    id: data._id || data.id,
    email: data.email,
    firstName: data.firstName || '',
    lastName: data.lastName || '',
    organism_id: data.organism_id,
    roles: data.roles || [],
  };
}

/**
 * Helper: Error handler for API responses
 */
async function handleApiError(response: Response): Promise<never> {
  try {
    const error = await response.json();
    throw new Error(error.message || error.detail || `HTTP ${response.status}`);
  } catch {
    throw new Error(`HTTP ${response.status}: Request failed`);
  }
}

/**
 * GROUP SERVICE OBJECT
 * Module pattern: export const groupService = { methods }
 */
const groupServiceBase = {
  /**
   * LIST: Get all groups, optionally filtered by organism
   */
  list: async (organismId?: string): Promise<Group[]> => {
    const params = new URLSearchParams();
    if (organismId) params.append('organism_id', organismId);

    const url = `${GROUPS_URL}/all${params.toString() ? '?' + params.toString() : ''}`;
    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return Array.isArray(data) ? data.map(transformGroupResponse) : [];
  },

  /**
   * CREATE: Create a new group
   */
  create: async (payload: CreateGroupPayload): Promise<Group> => {
    const response = await fetch(`${GROUPS_URL}/create`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify(payload),
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return transformGroupResponse(data);
  },

  /**
   * READ: Get single group by ID
   */
  get: async (groupId: string): Promise<Group> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return transformGroupResponse(data);
  },

  /**
   * UPDATE: Update group (name only; organism_id is immutable)
   */
  update: async (groupId: string, payload: UpdateGroupPayload): Promise<Group> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'include',
      body: JSON.stringify(payload),
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return transformGroupResponse(data);
  },

  /**
   * DELETE: Delete group (requires confirm at UI level)
   */
  delete: async (groupId: string): Promise<void> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
  },

  /**
   * MEMBERS: List member IDs for a group
   */
  listMembers: async (groupId: string): Promise<string[]> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}/members`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return data.membres || [];
  },

  /**
   * MEMBERS: Add user to group
   * IDEMPOTENCE: Returns current group state if user already member
   */
  addMember: async (groupId: string, userId: string): Promise<void> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}/members/${userId}`, {
      method: 'POST',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
  },

  /**
   * MEMBERS: Remove user from group
   * IDEMPOTENCE: No-op if user not in group
   */
  removeMember: async (groupId: string, userId: string): Promise<void> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}/members/${userId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
  },

  /**
   * USERS: Get all users (for member dropdown)
   * Returns users with their details (id, email, name, roles, organism_id)
   *
   * CLIENT-SIDE FILTERING: Filter by organism_id before displaying in dropdown
   * to avoid cross-org member adds (server-side validation coming in backend ticket)
   */
  getAllUsers: async (): Promise<User[]> => {
    const response = await fetch(`${USERS_URL}/`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return Array.isArray(data) ? data.map(transformUserResponse) : [];
  },
};

/**
 * LEGACY WRAPPER INTERFACE
 * Defines types for backward-compatible legacy methods
 * Ensures Phase 2+ code calling new methods still gets full type checking
 */
interface LegacyWrappers {
  getAllGroups: (orgId?: string) => Promise<GroupResponse[]>;
  getGroup: (groupId: string) => Promise<GroupResponse>;
  createGroup: (payload: CreateGroupPayload) => Promise<GroupResponse>;
  updateGroup: (groupId: string, payload: UpdateGroupPayload) => Promise<GroupResponse>;
  deleteGroup: (groupId: string) => Promise<void>;
  listMembersWithDetails: (groupId: string) => Promise<GroupMember[]>;
}

// Add legacy wrapper methods
const legacyWrappers: LegacyWrappers = {
  getAllGroups: async (orgId?: string): Promise<GroupResponse[]> => {
    const groups = await groupServiceBase.list(orgId);
    return groups.map(g => ({
      _id: g.id,
      name: g.name,
      organism_id: g.organism_id,
      membres: g.membres,
      created_at: g.created_at,
      updated_at: g.updated_at
    }));
  },
  getGroup: async (groupId: string): Promise<GroupResponse> => {
    const group = await groupServiceBase.get(groupId);
    return {
      _id: group.id,
      name: group.name,
      organism_id: group.organism_id,
      membres: group.membres,
      created_at: group.created_at,
      updated_at: group.updated_at
    };
  },
  createGroup: async (payload: CreateGroupPayload): Promise<GroupResponse> => {
    const group = await groupServiceBase.create(payload);
    return {
      _id: group.id,
      name: group.name,
      organism_id: group.organism_id,
      membres: group.membres,
      created_at: group.created_at,
      updated_at: group.updated_at
    };
  },
  updateGroup: async (groupId: string, payload: UpdateGroupPayload): Promise<GroupResponse> => {
    const group = await groupServiceBase.update(groupId, payload);
    return {
      _id: group.id,
      name: group.name,
      organism_id: group.organism_id,
      membres: group.membres,
      created_at: group.created_at,
      updated_at: group.updated_at
    };
  },
  deleteGroup: (groupId: string) => groupServiceBase.delete(groupId),
  listMembersWithDetails: (groupId: string) =>
    groupServiceBase.listMembers(groupId).then(ids =>
      ids.map(id => ({ id, email: '', name: '', roles: [] }))
    ),
};

export const groupService = { ...groupServiceBase, ...legacyWrappers };



/**
 * LEGACY TYPE EXPORTS FOR BACKWARD COMPATIBILITY
 * These maintain the old interface shape for existing components
 * TODO: Remove once all components using these are refactored
 */
export interface GroupResponse {
  _id: string;
  name: string;
  organism_id: string;
  membres: string[];
  created_at?: string;
  updated_at?: string;
}
export type GroupCreateRequest = CreateGroupPayload;
export type GroupUpdateRequest = UpdateGroupPayload;
