/**
 * Module de service de l'API des groupes
 *
 * Gère tous les appels API relatifs aux groupes vers les endpoints /groups du backend
 * Modèle de module de service : aucune instanciation, il suffit d'importer et d'utiliser
 *
 * FONCTIONNALITÉS :
 * - CRUD complet des groupes
 * - Gestion des membres (ajout, retrait, liste)
 * - Recherche d'utilisateurs pour les listes déroulantes de membres
 * - Authentification par cookie HttpOnly (credentials: include)
 */

import { Group, User, GroupMember, CreateGroupPayload, UpdateGroupPayload } from '@/types/group';

/**
 * Export de type hérité, conservé pour la compatibilité avec les composants existants
 * TODO : à supprimer une fois GroupMembers.tsx réécrit (phase 3)
 */
export type MemberDetails = GroupMember;

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api';
const GROUPS_URL = `${API_BASE_URL}/groups`;
const USERS_URL = `${API_BASE_URL}/users`;

/**
 * Utilitaire : transforme la réponse de l'API de { _id, ... } en { id, ... }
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
 * Utilitaire : transforme la réponse utilisateur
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
 * Utilitaire : gestionnaire d'erreurs pour les réponses de l'API
 */
async function handleApiError(response: Response): Promise<never> {
  // Le corps n'est lu que dans le try : l'erreur finale est levée EN DEHORS, sinon le catch
  // l'avalait et remplaçait toujours le message du serveur par un texte générique.
  let message = `HTTP ${response.status} : la requête a échoué`;
  try {
    const error = await response.json();
    const detail = typeof error?.detail === 'string' ? error.detail : undefined;
    message = error?.message || detail || message;
  } catch {
    // Corps absent ou non JSON : on garde le message générique
  }
  throw new Error(message);
}

/**
 * OBJET DU SERVICE DE GROUPES
 * Modèle de module : export const groupService = { méthodes }
 */
const groupServiceBase = {
  /**
   * LISTE : récupère tous les groupes, avec un filtre facultatif par organisme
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
   * CRÉATION : crée un nouveau groupe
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
   * LECTURE : récupère un groupe par son identifiant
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
   * MISE À JOUR : met à jour un groupe (nom uniquement ; organism_id est immuable)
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
   * SUPPRESSION : supprime un groupe (la confirmation est demandée côté interface)
   */
  delete: async (groupId: string): Promise<void> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
  },

  /**
   * MEMBRES : liste les identifiants des membres d'un groupe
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
   * MEMBRES : ajoute un utilisateur au groupe
   * IDEMPOTENCE : renvoie l'état actuel du groupe si l'utilisateur en est déjà membre
   */
  addMember: async (groupId: string, userId: string): Promise<void> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}/members/${userId}`, {
      method: 'POST',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
  },

  /**
   * MEMBRES : retire un utilisateur du groupe
   * IDEMPOTENCE : sans effet si l'utilisateur n'est pas dans le groupe
   */
  removeMember: async (groupId: string, userId: string): Promise<void> => {
    const response = await fetch(`${GROUPS_URL}/${groupId}/members/${userId}`, {
      method: 'DELETE',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
  },

  /**
   * UTILISATEURS : récupère les utilisateurs accessibles à l'utilisateur courant (pour la liste déroulante des membres)
   * Renvoie les utilisateurs avec leurs détails (id, email, nom, rôles, organism_id),
   * filtrés côté serveur selon le rôle : SuperAdmin -> tous, Admin -> son organisme,
   * Formateur -> son groupe, Formé -> lui-même uniquement.
   */
  getAllUsers: async (): Promise<User[]> => {
    const response = await fetch(`${USERS_URL}/management/accessible`, {
      method: 'GET',
      credentials: 'include',
    });

    if (!response.ok) await handleApiError(response);
    const data = await response.json();
    return Array.isArray(data) ? data.map(transformUserResponse) : [];
  },
};

/**
 * INTERFACE DES ENVELOPPES HÉRITÉES
 * Définit les types des méthodes héritées, conservées pour la compatibilité
 * Garantit que le code des phases 2 et suivantes qui appelle les nouvelles méthodes reste entièrement typé
 */
interface LegacyWrappers {
  getAllGroups: (orgId?: string) => Promise<GroupResponse[]>;
  getGroup: (groupId: string) => Promise<GroupResponse>;
  createGroup: (payload: CreateGroupPayload) => Promise<GroupResponse>;
  updateGroup: (groupId: string, payload: UpdateGroupPayload) => Promise<GroupResponse>;
  deleteGroup: (groupId: string) => Promise<void>;
  listMembersWithDetails: (groupId: string) => Promise<GroupMember[]>;
}

// Ajoute les méthodes d'enveloppe héritées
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
 * EXPORTS DE TYPES HÉRITÉS (COMPATIBILITÉ ASCENDANTE)
 * Ils conservent l'ancienne forme d'interface pour les composants existants
 * TODO : à supprimer une fois tous les composants concernés refactorisés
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
