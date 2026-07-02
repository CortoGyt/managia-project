/**
 * Session API Service
 *
 * Handles all session-related API calls to backend /sessions endpoints
 *
 * REFACTORED (Phase 4):
 * - group_id is REQUIRED (not derived from file)
 * - Participants come from group.membres, not from CSV file
 * - Session creation no longer accepts file upload
 */

import { API_BASE_URL } from '@/lib/constants';

export interface SessionCreateRequest {
  session_name: string;
  description?: string;
  formateur_name: string;
  start_time: string; // ISO datetime
  group_id: string; // MongoDB ObjectId
  organization_id: string;
  status?: 'En cours' | 'Terminé';
  end_time?: string; // ISO datetime (optional - defaults to start + 2h)
}

export interface SessionUpdateRequest {
  description?: string;
  start_time?: string;
  end_time?: string;
  status?: 'En cours' | 'Terminé';
}

export interface SessionResponse {
  _id: string;
  session_name: string;
  description?: string;
  start_time: string;
  end_time: string;
  formateur_name: string;
  organization_id: string;
  group_id: string;
  status: 'En cours' | 'Terminé';
  created_at?: string;
  updated_at?: string;
}

export class SessionService {
  private baseUrl = `${API_BASE_URL}/sessions`;

  /**
   * Create a new session
   */
  async createSession(data: SessionCreateRequest): Promise<SessionResponse> {
    const response = await fetch(`${this.baseUrl}/create_session`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to create session');
    }

    return response.json();
  }

  /**
   * Get all sessions with optional filtering
   */
  async getAllSessions(
    groupId?: string,
    status?: 'En cours' | 'Terminé'
  ): Promise<SessionResponse[]> {
    const params = new URLSearchParams();
    if (groupId) params.append('group_id', groupId);
    if (status) params.append('status', status);

    const url = `${this.baseUrl}/all_session/?${params.toString()}`;
    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch sessions');
    }

    return response.json();
  }

  /**
   * Get single session by ID
   */
  async getSession(sessionId: string): Promise<SessionResponse> {
    const response = await fetch(`${this.baseUrl}/get/${sessionId}`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch session');
    }

    return response.json();
  }

  /**
   * Update session
   *
   * Immutable fields: session_name, group_id, formateur_name, organization_id
   */
  async updateSession(
    sessionId: string,
    data: SessionUpdateRequest
  ): Promise<SessionResponse> {
    const response = await fetch(`${this.baseUrl}/update/${sessionId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to update session');
    }

    return response.json();
  }

  /**
   * Delete session
   */
  async deleteSession(sessionId: string): Promise<{ message: string }> {
    const response = await fetch(`${this.baseUrl}/delete/${sessionId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete session');
    }

    return response.json();
  }

  /**
   * Mark session as complete (status = "Terminé")
   */
  async markSessionComplete(sessionId: string): Promise<SessionResponse> {
    const response = await fetch(`${this.baseUrl}/mark_complete/${sessionId}`, {
      method: 'POST',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to mark session complete');
    }

    return response.json();
  }
}

export const sessionService = new SessionService();
