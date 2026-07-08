'use client';

import { useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { groupService } from '@/services/groupService';
import { GroupMember, User } from '@/types/group';

/**
 * useGroupMembers - Manage group members with full user details
 *
 * Fetches member IDs, hydrates them into full GroupMember objects,
 * and provides an org-filtered list of addable users.
 *
 * @param groupId - The group ID
 * @param organismId - The group's organism ID (required for filtering addable users)
 * @returns Object with members, addableUsers, add/remove functions, and loading states
 */
export function useGroupMembers(groupId: string, organismId: string) {
  const queryClient = useQueryClient();

  // 1. Fetch member IDs from the group
  const memberIdsQuery = useQuery(
    ['groupMemberIds', groupId],
    () => groupService.listMembers(groupId),
    { enabled: !!groupId }
  );

  // 2. Fetch all users (for hydration + addable users dropdown)
  const allUsersQuery = useQuery(
    ['allUsers'],
    () => groupService.getAllUsers(),
    { staleTime: 5 * 60 * 1000 }
  );

  // 3. Hydrate member IDs into full GroupMember objects
  const members: GroupMember[] = useMemo(() => {
    const ids = memberIdsQuery.data ?? [];
    const users = allUsersQuery.data ?? [];

    // Build a map for O(1) lookup
    const userMap = new Map(users.map(u => [u.id, u]));

    // Map IDs to full user objects, filter out any missing users
    return ids
      .map(id => userMap.get(id))
      .filter((u): u is User => !!u)
      .map(u => ({
        id: u.id,
        email: u.email,
        name: `${u.firstName} ${u.lastName}`.trim(),
        roles: u.roles,
      }));
  }, [memberIdsQuery.data, allUsersQuery.data]);

  // 4. Filter addable users: same organism + not already a member
  const addableUsers: User[] = useMemo(() => {
    const users = allUsersQuery.data ?? [];
    const memberIds = new Set(memberIdsQuery.data ?? []);

    return users.filter(
      u => u.organism_id === organismId && !memberIds.has(u.id)
    );
  }, [allUsersQuery.data, memberIdsQuery.data, organismId]);

  // 5. Add member mutation
  const addMutation = useMutation(
    (userId: string) => groupService.addMember(groupId, userId),
    {
      onSuccess: () => {
        // Refetch member IDs when a new member is added
        queryClient.invalidateQueries(['groupMemberIds', groupId]);
        // Invalidate group list so member count updates
        queryClient.invalidateQueries(['groups', organismId]);
      },
    }
  );

  // 6. Remove member mutation
  const removeMutation = useMutation(
    (userId: string) => groupService.removeMember(groupId, userId),
    {
      onSuccess: () => {
        // Refetch member IDs when a member is removed
        queryClient.invalidateQueries(['groupMemberIds', groupId]);
        // Invalidate group list so member count updates
        queryClient.invalidateQueries(['groups', organismId]);
      },
    }
  );

  return {
    members,
    addableUsers,
    isLoading: memberIdsQuery.isLoading || allUsersQuery.isLoading,
    error: memberIdsQuery.error || allUsersQuery.error,
    addMember: addMutation.mutate,
    isAdding: addMutation.isLoading,
    removeMember: removeMutation.mutate,
    isRemoving: removeMutation.isLoading,
  };
}
