/**
 * Session Template API Service
 *
 * Handles all session template-related API calls to backend /session_templates endpoints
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
  start_time: string; // ISO string
  end_time?: string;
  session_name?: string;
  description?: string;
}

export class SessionTemplateService {
  private baseUrl = `${API_BASE_URL}/session-templates`;

  /**
   * Create a new session template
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
      throw new Error(error.detail || 'Failed to create template');
    }

    return response.json();
  }

  /**
   * Get all session templates with optional filtering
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
      throw new Error(error.detail || 'Failed to fetch templates');
    }

    return response.json();
  }

  /**
   * Get single session template by ID
   */
  async getTemplate(templateId: string): Promise<SessionTemplate> {
    const response = await fetch(`${this.baseUrl}/${templateId}`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to fetch template');
    }

    return response.json();
  }

  /**
   * Update session template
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
      throw new Error(error.detail || 'Failed to update template');
    }

    return response.json();
  }

  /**
   * Delete session template
   */
  async deleteTemplate(templateId: string): Promise<{ message: string }> {
    const response = await fetch(`${this.baseUrl}/${templateId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Failed to delete template');
    }

    return response.json();
  }

  /**
   * Clone a session template into a real session instance
   * Creates a new Session with template fields + instance-specific fields from the request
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
      throw new Error(error.detail || error.message || 'Failed to clone template');
    }

    return response.json();
  }
}

export const sessionTemplateService = new SessionTemplateService();
