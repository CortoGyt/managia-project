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
 * - Authentification par cookie HttpOnly (envoyé par appelerApi, qui renvoie aussi vers la connexion sur un 401)
 */

import { Group, User, CreateGroupPayload, UpdateGroupPayload } from '@/types/group';
import { API_BASE_URL } from '@/lib/constants';
import { appelerApi } from '@/lib/apiFetch';

const GROUPS_URL = `${API_BASE_URL}/groups`;
const USERS_URL = `${API_BASE_URL}/users`;

/**
 * Utilitaire : transforme la réponse de l'API de { _id, ... } en { id, ... }
 */
// Groupe ou utilisateur tel que renvoyé par l'API (_id ou id selon l'endpoint)
interface DocumentApi {
  _id?: string;
  id?: string;
  [champ: string]: unknown;
}

function transformerReponseGroupe(data: DocumentApi & Partial<Group>): Group {
  return {
    id: data._id || data.id || '',
    name: data.name ?? '',
    organism_id: data.organism_id ?? '',
    membres: data.membres || [],
    created_at: data.created_at ?? '',
    updated_at: data.updated_at ?? '',
  };
}

/**
 * Utilitaire : transforme la réponse utilisateur
 */
function transformerReponseUtilisateur(
  data: DocumentApi & { email?: string; prenom?: string; nom?: string; organism_id?: string; roles?: string[] }
): User {
  return {
    id: data._id || data.id || '',
    email: data.email ?? '',
    firstName: data.prenom || '',
    lastName: data.nom || '',
    organism_id: data.organism_id ?? '',
    roles: data.roles || [],
  };
}

/**
 * Utilitaire : gestionnaire d'erreurs pour les réponses de l'API
 */
async function gererErreurApi(response: Response): Promise<never> {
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
export const groupService = {
  /**
   * LISTE : récupère tous les groupes, avec un filtre facultatif par organisme
   */
  list: async (organismId?: string): Promise<Group[]> => {
    const params = new URLSearchParams();
    if (organismId) params.append('organism_id', organismId);

    const url = `${GROUPS_URL}/all${params.toString() ? '?' + params.toString() : ''}`;
    const response = await appelerApi(url, {
      method: 'GET',
    });

    if (!response.ok) await gererErreurApi(response);
    const data = await response.json();
    return Array.isArray(data) ? data.map(transformerReponseGroupe) : [];
  },

  /**
   * CRÉATION : crée un nouveau groupe
   */
  create: async (payload: CreateGroupPayload): Promise<Group> => {
    const response = await appelerApi(`${GROUPS_URL}/create`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!response.ok) await gererErreurApi(response);
    const data = await response.json();
    return transformerReponseGroupe(data);
  },

  /**
   * LECTURE : récupère un groupe par son identifiant
   */
  get: async (groupId: string): Promise<Group> => {
    const response = await appelerApi(`${GROUPS_URL}/${groupId}`, {
      method: 'GET',
    });

    if (!response.ok) await gererErreurApi(response);
    const data = await response.json();
    return transformerReponseGroupe(data);
  },

  /**
   * MISE À JOUR : met à jour un groupe (nom uniquement ; organism_id est immuable)
   */
  update: async (groupId: string, payload: UpdateGroupPayload): Promise<Group> => {
    const response = await appelerApi(`${GROUPS_URL}/${groupId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!response.ok) await gererErreurApi(response);
    const data = await response.json();
    return transformerReponseGroupe(data);
  },

  /**
   * SUPPRESSION : supprime un groupe (la confirmation est demandée côté interface)
   */
  delete: async (groupId: string): Promise<void> => {
    const response = await appelerApi(`${GROUPS_URL}/${groupId}`, {
      method: 'DELETE',
    });

    if (!response.ok) await gererErreurApi(response);
  },

  /**
   * MEMBRES : liste les identifiants des membres d'un groupe
   */
  listMembers: async (groupId: string): Promise<string[]> => {
    const response = await appelerApi(`${GROUPS_URL}/${groupId}/members`, {
      method: 'GET',
    });

    if (!response.ok) await gererErreurApi(response);
    const data = await response.json();
    return data.membres || [];
  },

  /**
   * MEMBRES : ajoute un utilisateur au groupe
   * IDEMPOTENCE : renvoie l'état actuel du groupe si l'utilisateur en est déjà membre
   */
  addMember: async (groupId: string, userId: string): Promise<void> => {
    const response = await appelerApi(`${GROUPS_URL}/${groupId}/members/${userId}`, {
      method: 'POST',
    });

    if (!response.ok) await gererErreurApi(response);
  },

  /**
   * MEMBRES : retire un utilisateur du groupe
   * IDEMPOTENCE : sans effet si l'utilisateur n'est pas dans le groupe
   */
  removeMember: async (groupId: string, userId: string): Promise<void> => {
    const response = await appelerApi(`${GROUPS_URL}/${groupId}/members/${userId}`, {
      method: 'DELETE',
    });

    if (!response.ok) await gererErreurApi(response);
  },

  /**
   * UTILISATEURS : récupère les utilisateurs accessibles à l'utilisateur courant (pour la liste déroulante des membres)
   * Renvoie les utilisateurs avec leurs détails (id, email, nom, rôles, organism_id),
   * filtrés côté serveur selon le rôle : SuperAdmin -> tous, Admin -> son organisme,
   * Formateur -> son groupe, Formé -> lui-même uniquement.
   */
  getAllUsers: async (): Promise<User[]> => {
    const response = await appelerApi(`${USERS_URL}/management/accessible`, {
      method: 'GET',
    });

    if (!response.ok) await gererErreurApi(response);
    const data = await response.json();
    return Array.isArray(data) ? data.map(transformerReponseUtilisateur) : [];
  },
};
