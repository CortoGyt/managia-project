/**
 * Group Management Type Definitions
 *
 * Backend API reference:
 * - Field naming: organism_id (NOT org_id)
 * - ObjectIds returned as strings
 * - Timestamps: ISO 8601 format
 */

/**
 * Represents a single group in the system
 * Groups are collections of users within an organization
 */
export interface Group {
  id: string; // MongoDB _id as string
  name: string; // Display name (e.g., "Promo 2026 - Data Science")
  organism_id: string; // Organization ID (immutable after creation)
  membres: string[]; // Array of user IDs (strings)
  created_at: string; // ISO 8601 timestamp
  updated_at: string; // ISO 8601 timestamp
}

/**
 * User interface for member management
 * Includes fields needed for dropdown filtering and display
 */
export interface User {
  id: string; // MongoDB _id as string
  email: string;
  firstName: string;
  lastName: string;
  organism_id: string; // For org-scoped filtering
  roles: string[]; // ['SuperAdmin', 'Admin', 'Formateur', 'Étudiant', etc.]
}

/**
 * Represents a group member (user in context of group membership)
 * Includes details for displaying in member list with roles
 */
export interface GroupMember {
  id: string; // User MongoDB _id
  email: string;
  name: string; // Display name
  roles: string[]; // Roles for display
}


/**
 * Payload for creating a new group
 */
export interface CreateGroupPayload {
  name: string;
  organism_id: string;
}

/**
 * Payload for updating an existing group
 * Note: organism_id is immutable (not included here)
 */
export interface UpdateGroupPayload {
  name?: string;
  // membres should be updated via separate add/remove member endpoints
}

/**
 * API error response shape
 */
export interface ApiError {
  error: string;
  message: string;
  status: number;
  request_id?: string;
}

/**
 * React Hook Form field values for group form
 */
export interface GroupFormFields {
  name: string;
  organism_id: string;
}
