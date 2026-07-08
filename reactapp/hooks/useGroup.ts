/**
 * Custom hook for managing groups
 *
 * Provides state management and convenience methods for group operations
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

  // Fetch all groups
  const fetchAllGroups = useCallback(async (organismId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await groupService.getAllGroups(organismId);
      setGroups(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch groups';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Fetch single group
  const fetchGroup = useCallback(async (groupId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await groupService.getGroup(groupId);
      setCurrentGroup(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch group';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Create group
  const createGroup = useCallback(async (data: GroupCreateRequest) => {
    setLoading(true);
    setError(null);
    try {
      const newGroup = await groupService.createGroup(data);
      setGroups((prev) => [...prev, newGroup]);
      return newGroup;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to create group';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Update group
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
        const message = err instanceof Error ? err.message : 'Failed to update group';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentGroup]
  );

  // Delete group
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
      const message = err instanceof Error ? err.message : 'Failed to delete group';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [currentGroup]);

  // Add member to group
  const addMember = useCallback(
    async (groupId: string, userId: string) => {
      setLoading(true);
      setError(null);
      try {
        await groupService.addMember(groupId, userId);
        // Re-fetch group to get updated state (addMember now returns void)
        const updated = await groupService.getGroup(groupId);
        setGroups((prev) =>
          prev.map((g) => (g._id === groupId ? updated : g))
        );
        if (currentGroup?._id === groupId) {
          setCurrentGroup(updated);
        }
        return updated;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to add member';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentGroup]
  );

  // Remove member from group
  const removeMember = useCallback(
    async (groupId: string, userId: string) => {
      setLoading(true);
      setError(null);
      try {
        await groupService.removeMember(groupId, userId);
        // Re-fetch group to get updated state (removeMember now returns void)
        const updated = await groupService.getGroup(groupId);
        setGroups((prev) =>
          prev.map((g) => (g._id === groupId ? updated : g))
        );
        if (currentGroup?._id === groupId) {
          setCurrentGroup(updated);
        }
        return updated;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to remove member';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentGroup]
  );

  // Fetch group members with details
  const fetchGroupMembers = useCallback(async (groupId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await groupService.listMembersWithDetails(groupId);
      setGroupMembers(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch members';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return {
    // State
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

    // Cleanup
    clearError: () => setError(null),
    clearCurrent: () => setCurrentGroup(null),
    clearMembers: () => setGroupMembers([]),
  };
};
