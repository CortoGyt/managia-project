/**
 * Service d'API des sessions
 *
 * Gère tous les appels API relatifs aux sessions vers les endpoints /sessions du backend
 *
 * REFACTORISÉ (phase 4) :
 * - group_id est OBLIGATOIRE (il n'est plus déduit d'un fichier)
 * - Les participants proviennent de group.membres, et non d'un fichier CSV
 * - La création d'une session n'accepte plus de téléversement de fichier
 */

import { API_BASE_URL } from '@/lib/constants';

export interface SessionCreateRequest {
  session_name: string;
  description?: string;
  formateur_name: string;
  start_time: string; // Date et heure ISO
  group_id: string; // ObjectId MongoDB
  organization_id: string;
  status?: 'En cours' | 'Terminé';
  end_time?: string; // Date et heure ISO (optionnel : début + 2 h par défaut)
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
   * Crée une nouvelle session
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
      throw new Error(error.detail || 'Échec de la création de la session');
    }

    return response.json();
  }

  /**
   * Récupère toutes les sessions, avec un filtrage facultatif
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
      throw new Error(error.detail || 'Échec du chargement des sessions');
    }

    return response.json();
  }

  /**
   * Récupère une session par son identifiant
   */
  async getSession(sessionId: string): Promise<SessionResponse> {
    const response = await fetch(`${this.baseUrl}/get/${sessionId}`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec du chargement de la session');
    }

    return response.json();
  }

  /**
   * Met à jour une session
   *
   * Champs immuables : session_name, group_id, formateur_name, organization_id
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
      throw new Error(error.detail || 'Échec de la mise à jour de la session');
    }

    return response.json();
  }

  /**
   * Supprime une session
   */
  async deleteSession(sessionId: string): Promise<{ message: string }> {
    const response = await fetch(`${this.baseUrl}/delete/${sessionId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec de la suppression de la session');
    }

    return response.json();
  }

  /**
   * Marque la session comme terminée (status = "Terminé")
   */
  async markSessionComplete(sessionId: string): Promise<SessionResponse> {
    const response = await fetch(`${this.baseUrl}/mark_complete/${sessionId}`, {
      method: 'POST',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec de la clôture de la session');
    }

    return response.json();
  }
}

export const sessionService = new SessionService();
