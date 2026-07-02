/**
 * Application Constants
 */

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8002/api';

export const SESSION_STATUS = {
  EN_COURS: 'En cours',
  TERMINE: 'Terminé',
} as const;

export const USER_ROLES = {
  SUPERADMIN: 'SuperAdmin',
  ADMIN: 'Admin',
  FORMATEUR: 'Formateur',
  FORME: 'Formé',
} as const;
