/**
 * Group API Service
 *
 * Handles all group-related API calls to backend /groups endpoints
 *
 * FEATURES:
 * - Full CRUD for groups
 * - Member management (add, remove, list)
 * - ObjectId ↔ string conversion
 */

import { API_BASE_URL } from '@/lib/constants';

export interface GroupCreateRequest {
  name: string;
  organism_id: string; // MongoDB ObjectId
}

export interface GroupUpdateRequest {
  name?: string;
  membres?: string[]; // List of user MongoDB ObjectIds
}

export interface GroupResponse {
  _id: string;
  name: string;
  organism_id: string;
  membres: string[];
  created_at?: string;
  updated_at?: string;
}

export interface MemberDetails {
  id: string;
  email: string;
  name: string;
  roles: string[];
}

export class GroupService {
  private baseUrl = `${API_BASE_URL}/groups`;

  /**
   * Create a new group
   */
  async createGroup(data: GroupCreateRequest): Promise<GroupResponse> {
    const response = await fetch(`${this.baseUrl}/create`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to create group');
    }

    return response.json();
  }

  /**
   * Get all groups with optional organism filtering
   */
  async getAllGroups(organismId?: string): Promise<GroupResponse[]> {
    const params = new URLSearchParams();
    if (organismId) params.append('organism_id', organismId);

    const url = `${this.baseUrl}/all?${params.toString()}`;
    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch groups');
    }

    return response.json();
  }

  /**
   * Get single group by ID
   */
  async getGroup(groupId: string): Promise<GroupResponse> {
    const response = await fetch(`${this.baseUrl}/${groupId}`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch group');
    }

    return response.json();
  }

  /**
   * Update group
   *
   * Immutable fields: organism_id
   */
  async updateGroup(
    groupId: string,
    data: GroupUpdateRequest
  ): Promise<GroupResponse> {
    const response = await fetch(`${this.baseUrl}/${groupId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to update group');
    }

    return response.json();
  }

  /**
   * Delete group
   */
  async deleteGroup(groupId: string): Promise<{ message: string }> {
    const response = await fetch(`${this.baseUrl}/${groupId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete group');
    }

    return response.json();
  }

  // MEMBER MANAGEMENT

  /**
   * Add user to group
   *
   * IDEMPOTENCE: If user already in group, returns current group state
   */
  async addMember(groupId: string, userId: string): Promise<GroupResponse> {
    const response = await fetch(`${this.baseUrl}/${groupId}/members/${userId}`, {
      method: 'POST',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to add member');
    }

    return response.json();
  }

  /**
   * Remove user from group
   *
   * IDEMPOTENCE: If user not in group, returns current group state
   */
  async removeMember(groupId: string, userId: string): Promise<GroupResponse> {
    const response = await fetch(`${this.baseUrl}/${groupId}/members/${userId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to remove member');
    }

    return response.json();
  }

  /**
   * Get member IDs for a group
   */
  async getMembers(groupId: string): Promise<{ group_id: string; membres: string[] }> {
    const response = await fetch(`${this.baseUrl}/${groupId}/members`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch members');
    }

    return response.json();
  }

  /**
   * Get member details for a group
   *
   * Returns list with: id, email, name, roles
   */
  async listMembersWithDetails(groupId: string): Promise<MemberDetails[]> {
    const response = await fetch(`${this.baseUrl}/${groupId}/members/details`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch member details');
    }

    return response.json();
  }
}

export const groupService = new GroupService();
