/**
 * Hook personnalisé de gestion des groupes
 *
 * Fournit la gestion d'état et des méthodes pratiques pour les opérations sur les groupes
 */

'use client';

import { useState, useCallback } from 'react';
import {
  groupService,
  GroupResponse,
  MemberDetails,
  GroupCreateRequest,
  GroupUpdateRequest,
} from '@/services/groupService';

export const useGroup = () => {
  const [groups, setGroups] = useState<GroupResponse[]>([]);
  const [currentGroup, setCurrentGroup] = useState<GroupResponse | null>(null);
  const [groupMembers, setGroupMembers] = useState<MemberDetails[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Récupère tous les groupes
  const fetchAllGroups = useCallback(async (organismId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await groupService.getAllGroups(organismId);
      setGroups(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec du chargement des groupes';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Récupère un seul groupe
  const fetchGroup = useCallback(async (groupId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await groupService.getGroup(groupId);
      setCurrentGroup(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec du chargement du groupe';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Crée un groupe
  const createGroup = useCallback(async (data: GroupCreateRequest) => {
    setLoading(true);
    setError(null);
    try {
      const newGroup = await groupService.createGroup(data);
      setGroups((prev) => [...prev, newGroup]);
      return newGroup;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec de la création du groupe';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Met à jour un groupe
  const updateGroup = useCallback(
    async (groupId: string, data: GroupUpdateRequest) => {
      setLoading(true);
      setError(null);
      try {
        const updated = await groupService.updateGroup(groupId, data);
        setGroups((prev) =>
          prev.map((g) => (g._id === groupId ? updated : g))
        );
        if (currentGroup?._id === groupId) {
          setCurrentGroup(updated);
        }
        return updated;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Échec de la mise à jour du groupe';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentGroup]
  );

  // Supprime un groupe
  const deleteGroup = useCallback(async (groupId: string) => {
    setLoading(true);
    setError(null);
    try {
      await groupService.deleteGroup(groupId);
      setGroups((prev) => prev.filter((g) => g._id !== groupId));
      if (currentGroup?._id === groupId) {
        setCurrentGroup(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec de la suppression du groupe';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [currentGroup]);

  // Ajoute un membre au groupe
  const addMember = useCallback(
    async (groupId: string, userId: string) => {
      setLoading(true);
      setError(null);
      try {
        await groupService.addMember(groupId, userId);
        // Recharge le groupe pour obtenir l'état à jour (addMember ne renvoie plus de valeur)
        const updated = await groupService.getGroup(groupId);
        setGroups((prev) =>
          prev.map((g) => (g._id === groupId ? updated : g))
        );
        if (currentGroup?._id === groupId) {
          setCurrentGroup(updated);
        }
        return updated;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Échec de l\'ajout du membre';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentGroup]
  );

  // Retire un membre du groupe
  const removeMember = useCallback(
    async (groupId: string, userId: string) => {
      setLoading(true);
      setError(null);
      try {
        await groupService.removeMember(groupId, userId);
        // Recharge le groupe pour obtenir l'état à jour (removeMember ne renvoie plus de valeur)
        const updated = await groupService.getGroup(groupId);
        setGroups((prev) =>
          prev.map((g) => (g._id === groupId ? updated : g))
        );
        if (currentGroup?._id === groupId) {
          setCurrentGroup(updated);
        }
        return updated;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Échec du retrait du membre';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentGroup]
  );

  // Récupère les membres du groupe avec leurs détails
  const fetchGroupMembers = useCallback(async (groupId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await groupService.listMembersWithDetails(groupId);
      setGroupMembers(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec du chargement des membres';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return {
    // État
    groups,
    currentGroup,
    groupMembers,
    loading,
    error,

    // Actions
    fetchAllGroups,
    fetchGroup,
    createGroup,
    updateGroup,
    deleteGroup,
    addMember,
    removeMember,
    fetchGroupMembers,

    // Nettoyage
    clearError: () => setError(null),
    clearCurrent: () => setCurrentGroup(null),
    clearMembers: () => setGroupMembers([]),
  };
};
