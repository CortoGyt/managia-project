/**
 * Service d'API des templates de session
 *
 * Gère tous les appels API relatifs aux templates de session vers les endpoints /session_templates du backend
 */

import { API_BASE_URL } from '@/lib/constants';
import { SessionTemplate, Session } from '@/types';

export interface SessionTemplateCreateRequest {
  name: string;
  description?: string;
  template_type: 'video_course' | 'text_course' | 'image_course';
  model_allocation?: string[];
  default_duration: number;
  organization_id?: string;
}

export interface SessionTemplateUpdateRequest {
  description?: string;
  model_allocation?: string[];
  default_duration?: number;
}

export interface CloneSessionTemplateRequest {
  group_id: string;
  formateur_id: string;
  start_time: string; // Chaîne ISO
  end_time?: string;
  session_name?: string;
  description?: string;
}

export class SessionTemplateService {
  private baseUrl = `${API_BASE_URL}/session-templates`;

  /**
   * Crée un nouveau template de session
   */
  async createTemplate(data: SessionTemplateCreateRequest): Promise<SessionTemplate> {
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
      throw new Error(error.detail || 'Échec de la création du template');
    }

    return response.json();
  }

  /**
   * Récupère tous les templates de session, avec un filtrage facultatif
   */
  async getAllTemplates(orgId?: string): Promise<SessionTemplate[]> {
    const params = new URLSearchParams();
    if (orgId) params.append('org_id', orgId);

    const url = `${this.baseUrl}/?${params.toString()}`;
    const response = await fetch(url, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec du chargement des templates');
    }

    return response.json();
  }

  /**
   * Récupère un template de session par son identifiant
   */
  async getTemplate(templateId: string): Promise<SessionTemplate> {
    const response = await fetch(`${this.baseUrl}/${templateId}`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec du chargement du template');
    }

    return response.json();
  }

  /**
   * Met à jour un template de session
   */
  async updateTemplate(
    templateId: string,
    data: SessionTemplateUpdateRequest
  ): Promise<SessionTemplate> {
    const response = await fetch(`${this.baseUrl}/${templateId}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec de la mise à jour du template');
    }

    return response.json();
  }

  /**
   * Supprime un template de session
   */
  async deleteTemplate(templateId: string): Promise<{ message: string }> {
    const response = await fetch(`${this.baseUrl}/${templateId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Échec de la suppression du template');
    }

    return response.json();
  }

  /**
   * Clone un template de session en une véritable instance de session
   * Crée une nouvelle Session avec les champs du template et les champs propres à l'instance issus de la requête
   */
  async cloneTemplate(
    templateId: string,
    data: CloneSessionTemplateRequest
  ): Promise<Session> {
    const response = await fetch(`${this.baseUrl}/${templateId}/clone`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include',
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.detail || error.message || 'Échec du clonage du template');
    }

    return response.json();
  }
}

export const sessionTemplateService = new SessionTemplateService();
