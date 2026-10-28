'use client';

import { useQuery, useMutation, useQueryClient } from 'react-query';
import { groupService } from '@/services/groupService';
import { Group } from '@/types/group';

/**
 * useGroups - Récupère et gère la liste des groupes
 *
 * @param organismId - Identifiant d'organisme facultatif pour filtrer les groupes
 * @returns { groups, isLoading, error, refetch }
 */
export function useGroups(organismId?: string) {
  const { data, isLoading, error, refetch } = useQuery(
    ['groups', organismId],
    () => groupService.list(organismId),
    // Rechargé à chaque affichage : un import CSV crée des groupes sans invalider ce cache
    { refetchOnMount: 'always' }
  );

  const groups = data ?? [];

  return {
    groups,
    isLoading,
    error,
    refetch,
  };
}

/**
 * useDeleteGroup - Supprime un groupe puis recharge la liste
 *
 * @returns { deleteGroup, isDeleting, error }
 * où deleteGroup(groupId) déclenche la mutation (à utiliser sans await)
 */
export function useDeleteGroup() {
  const queryClient = useQueryClient();

  const { mutateAsync, isLoading, error } = useMutation(
    (groupId: string) => groupService.delete(groupId),
    {
      onSuccess: () => {
        // Invalide la liste des groupes pour qu'elle se recharge automatiquement
        queryClient.invalidateQueries('groups');
      },
    }
  );

  return {
    deleteGroup: mutateAsync,
    isDeleting: isLoading,
    error,
  };
}
