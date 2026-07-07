'use client';

import { useQuery, useMutation, useQueryClient } from 'react-query';
import { groupService } from '@/services/groupService';
import { Group } from '@/types/group';

/**
 * useGroups - Fetch and manage list of groups
 *
 * @param organismId - Optional organism ID to filter groups by
 * @returns { groups, isLoading, error, refetch }
 */
export function useGroups(organismId?: string) {
  const { data, isLoading, error, refetch } = useQuery(
    ['groups', organismId],
    () => groupService.list(organismId),
    { staleTime: 5 * 60 * 1000 }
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
 * useDeleteGroup - Delete a group and refetch list
 *
 * @returns { deleteGroup, isDeleting, error }
 * where deleteGroup(groupId) is the mutation trigger (use without awaiting)
 */
export function useDeleteGroup() {
  const queryClient = useQueryClient();

  const { mutateAsync, isLoading, error } = useMutation(
    (groupId: string) => groupService.delete(groupId),
    {
      onSuccess: () => {
        // Invalidate groups list so it refetches automatically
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
