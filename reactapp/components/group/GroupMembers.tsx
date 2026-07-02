/**
 * Group Member Management Component
 *
 * Add/remove members from a group and view member list
 */

'use client';

import React, { useEffect, useState } from 'react';
import { useGroup } from '@/hooks/useGroup';
import { MemberDetails } from '@/services/groupService';

interface GroupMembersProps {
  groupId: string;
}

export const GroupMembers: React.FC<GroupMembersProps> = ({ groupId }) => {
  const {
    groupMembers,
    loading,
    error,
    fetchGroupMembers,
    addMember,
    removeMember,
    clearError,
  } = useGroup();

  const [newMemberId, setNewMemberId] = useState('');
  const [isAdding, setIsAdding] = useState(false);

  useEffect(() => {
    fetchGroupMembers(groupId);
  }, [groupId, fetchGroupMembers]);

  const handleAddMember = async () => {
    if (!newMemberId.trim()) return;

    setIsAdding(true);
    try {
      await addMember(groupId, newMemberId);
      setNewMemberId('');
      // Refresh member list
      await fetchGroupMembers(groupId);
    } catch (err) {
      console.error('Failed to add member:', err);
    } finally {
      setIsAdding(false);
    }
  };

  const handleRemoveMember = async (userId: string) => {
    if (window.confirm('Are you sure you want to remove this member?')) {
      try {
        await removeMember(groupId, userId);
        // Refresh member list
        await fetchGroupMembers(groupId);
      } catch (err) {
        console.error('Failed to remove member:', err);
      }
    }
  };

  if (loading && groupMembers.length === 0) {
    return <div className="p-4">Loading members...</div>;
  }

  return (
    <div className="p-4">
      <h3 className="text-lg font-bold mb-4">Group Members</h3>

      {error && (
        <div className="p-3 mb-4 bg-red-100 text-red-800 rounded">
          <p>Error: {error}</p>
          <button
            onClick={clearError}
            className="mt-2 px-2 py-1 text-sm bg-red-200 rounded hover:bg-red-300"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="mb-4 p-3 border rounded bg-gray-50">
        <label className="block text-sm font-medium mb-2">Add Member (User ID)</label>
        <div className="flex gap-2">
          <input
            type="text"
            value={newMemberId}
            onChange={(e) => setNewMemberId(e.target.value)}
            placeholder="Enter user MongoDB ID"
            className="flex-1 px-3 py-2 border rounded text-sm"
            disabled={isAdding}
          />
          <button
            onClick={handleAddMember}
            disabled={isAdding || !newMemberId.trim()}
            className="px-3 py-2 bg-blue-500 text-white rounded text-sm hover:bg-blue-600 disabled:opacity-50"
          >
            {isAdding ? 'Adding...' : 'Add'}
          </button>
        </div>
      </div>

      <div className="space-y-2">
        {groupMembers.length === 0 ? (
          <p className="text-gray-500 text-sm">No members in this group yet.</p>
        ) : (
          groupMembers.map((member: MemberDetails) => (
            <div
              key={member.id}
              className="p-3 border rounded bg-white flex justify-between items-center"
            >
              <div className="flex-1">
                <p className="font-medium">{member.name}</p>
                <p className="text-xs text-gray-600">{member.email}</p>
                <div className="mt-1 flex gap-1">
                  {member.roles.map((role) => (
                    <span
                      key={role}
                      className="inline-block px-2 py-0.5 text-xs bg-gray-200 rounded"
                    >
                      {role}
                    </span>
                  ))}
                </div>
              </div>
              <button
                onClick={() => handleRemoveMember(member.id)}
                className="px-3 py-1 text-sm bg-red-500 text-white rounded hover:bg-red-600"
              >
                Remove
              </button>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
