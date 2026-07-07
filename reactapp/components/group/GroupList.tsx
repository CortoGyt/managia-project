'use client';

import React from 'react';
import { useGroups } from '@/hooks/useGroups';
import { useDeleteGroup } from '@/hooks/useGroups';
import { useUser } from '@/components/user/UserContext';
import { Group } from '@/types/group';

interface GroupListProps {
  organismId?: string;
  onEditGroup: (groupId: string) => void;
  onManageMembers: (groupId: string) => void;
}

export const GroupList: React.FC<GroupListProps> = ({
  organismId,
  onEditGroup,
  onManageMembers,
}) => {
  const { groups, isLoading, error } = useGroups(organismId);
  const { deleteGroup, isDeleting } = useDeleteGroup();
  const { user } = useUser();

  const canEdit = user?.roles?.includes('SuperAdmin') || user?.roles?.includes('Admin');
  const canDelete = user?.roles?.includes('SuperAdmin') || user?.roles?.includes('Admin');
  const canManageMembers = user?.roles?.includes('SuperAdmin') || user?.roles?.includes('Admin');

  const handleDelete = async (groupId: string, groupName: string) => {
    if (window.confirm(`Are you sure you want to delete group "${groupName}"?`)) {
      try {
        await deleteGroup(groupId);
      } catch (err) {
        console.error('Failed to delete group:', err);
      }
    }
  };

  if (isLoading) {
    return <div className="p-4 text-center text-gray-600 dark:text-gray-400">Loading groups...</div>;
  }

  if (error) {
    return (
      <div className="p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-900 rounded text-red-800 dark:text-red-300">
        <p>Error loading groups: {error instanceof Error ? error.message : 'Unknown error'}</p>
      </div>
    );
  }

  if (!groups || groups.length === 0) {
    return <div className="p-4 text-center text-gray-600 dark:text-gray-400">No groups found</div>;
  }

  return (
    <div className="p-4">
      <h2 className="text-xl font-bold mb-4 dark:text-white">Groups</h2>

      <div className="overflow-x-auto border dark:border-gray-700 rounded">
        <table className="w-full dark:bg-gray-900">
          <thead className="bg-gray-100 dark:bg-gray-800 border-b dark:border-gray-700">
            <tr>
              <th className="px-4 py-3 text-left text-sm font-semibold dark:text-gray-200">Name</th>
              <th className="px-4 py-3 text-left text-sm font-semibold dark:text-gray-200">Organization</th>
              <th className="px-4 py-3 text-left text-sm font-semibold dark:text-gray-200">Members</th>
              <th className="px-4 py-3 text-left text-sm font-semibold dark:text-gray-200">Actions</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((group: Group) => (
              <tr key={group.id} className="border-b dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800">
                <td className="px-4 py-3 text-sm dark:text-gray-300">{group.name}</td>
                <td className="px-4 py-3 text-sm dark:text-gray-300">{group.organism_id || '—'}</td>
                <td className="px-4 py-3 text-sm dark:text-gray-300">{group.membres?.length || 0}</td>
                <td className="px-4 py-3 text-sm">
                  <div className="flex gap-2">
                    {canEdit && (
                      <button
                        onClick={() => onEditGroup(group.id)}
                        className="px-2 py-1 text-xs bg-blue-500 text-white rounded hover:bg-blue-600"
                      >
                        Edit
                      </button>
                    )}
                    {canManageMembers && (
                      <button
                        onClick={() => onManageMembers(group.id)}
                        className="px-2 py-1 text-xs bg-green-500 text-white rounded hover:bg-green-600"
                      >
                        Manage Members
                      </button>
                    )}
                    {canDelete && (
                      <button
                        onClick={() => handleDelete(group.id, group.name)}
                        disabled={isDeleting}
                        className="px-2 py-1 text-xs bg-red-500 text-white rounded hover:bg-red-600 disabled:opacity-50"
                      >
                        {isDeleting ? 'Deleting...' : 'Delete'}
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
