'use client';

import React, { useMemo, useState } from 'react';
import { useGroupMembers } from '@/hooks/useGroupMembers';
import { useUser } from '@/components/user/UserContext';

interface GroupMembersProps {
  groupId: string;
  organismId: string;
}

export const GroupMembers: React.FC<GroupMembersProps> = ({ groupId, organismId }) => {
  const {
    members,
    addableUsers,
    isLoading,
    error,
    addMember,
    isAdding,
    removeMember,
    isRemoving,
  } = useGroupMembers(groupId, organismId);

  const { user } = useUser();
  const [searchQuery, setSearchQuery] = useState('');

  // Check if current user can manage members
  const canManageMembers =
    user?.roles?.includes('SuperAdmin') ||
    user?.roles?.includes('Admin') ||
    user?.roles?.includes('Formateur');

  // Filter addable users by search query
  const filteredAddableUsers = useMemo(() => {
    if (!searchQuery.trim()) return addableUsers;
    const query = searchQuery.toLowerCase();
    return addableUsers.filter(
      (u) =>
        u.email.toLowerCase().includes(query) ||
        u.firstName.toLowerCase().includes(query) ||
        u.lastName.toLowerCase().includes(query)
    );
  }, [addableUsers, searchQuery]);

  const handleRemoveMember = async (userId: string, userName: string) => {
    if (window.confirm(`Remove "${userName}" from this group?`)) {
      try {
        await removeMember(userId);
      } catch (err) {
        console.error('Failed to remove member:', err);
      }
    }
  };

  const handleAddMember = async (userId: string) => {
    try {
      await addMember(userId);
      setSearchQuery(''); // Clear search after add
    } catch (err) {
      console.error('Failed to add member:', err);
    }
  };

  if (isLoading && (!members || members.length === 0)) {
    return <div className="p-4 text-center text-gray-600">Loading members...</div>;
  }

  const errorMessage = error instanceof Error ? error.message : error ? 'Error loading members' : null;

  return (
    <div className="p-4">
      <h3 className="text-lg font-bold mb-4">Group Members</h3>

      {errorMessage && (
        <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-red-800 text-sm">
          {errorMessage}
        </div>
      )}

      {/* Current Members Section */}
      <div className="mb-6">
        <h4 className="font-semibold text-sm mb-3">Current Members</h4>
        {members && members.length > 0 ? (
          <div className="border rounded overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-gray-100 border-b">
                <tr>
                  <th className="px-3 py-2 text-left">Name</th>
                  <th className="px-3 py-2 text-left">Email</th>
                  <th className="px-3 py-2 text-left">Roles</th>
                  <th className="px-3 py-2 text-left">Action</th>
                </tr>
              </thead>
              <tbody>
                {members.map((member) => (
                  <tr key={member.id} className="border-b hover:bg-gray-50">
                    <td className="px-3 py-2">{member.name}</td>
                    <td className="px-3 py-2 text-gray-600">{member.email}</td>
                    <td className="px-3 py-2">
                      <div className="flex flex-wrap gap-1">
                        {member.roles && member.roles.length > 0 ? (
                          member.roles.map((role) => (
                            <span
                              key={role}
                              className="inline-block px-2 py-0.5 text-xs bg-blue-100 text-blue-800 rounded"
                            >
                              {role}
                            </span>
                          ))
                        ) : (
                          <span className="text-xs text-gray-500">—</span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2">
                      {canManageMembers && (
                        <button
                          onClick={() => handleRemoveMember(member.id, member.name)}
                          disabled={isRemoving}
                          className="px-2 py-1 text-xs bg-red-500 text-white rounded hover:bg-red-600 disabled:opacity-50"
                        >
                          {isRemoving ? 'Removing...' : 'Remove'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-3 text-center text-gray-500 text-sm">No members yet</div>
        )}
      </div>

      {/* Add Member Section */}
      {canManageMembers && (
        <div className="border rounded p-4 bg-gray-50">
          <h4 className="font-semibold text-sm mb-3">Add Member</h4>

          <div className="space-y-3">
            {/* Search/Filter Input */}
            <div>
              <label htmlFor="member-search" className="block text-xs font-medium mb-1">
                Search by name or email
              </label>
              <input
                id="member-search"
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Type to filter..."
                className="w-full px-3 py-2 border rounded text-sm"
                disabled={isAdding}
              />
            </div>

            {/* Member Dropdown Select */}
            <div>
              <label htmlFor="member-select" className="block text-xs font-medium mb-1">
                Select user
              </label>
              {filteredAddableUsers && filteredAddableUsers.length > 0 ? (
                <div className="flex gap-2">
                  <select
                    id="member-select"
                    onChange={(e) => {
                      if (e.target.value) {
                        handleAddMember(e.target.value);
                        e.target.value = ''; // Reset selection
                      }
                    }}
                    disabled={isAdding}
                    className="flex-1 px-3 py-2 border rounded text-sm"
                    defaultValue=""
                  >
                    <option value="">Select a user to add...</option>
                    {filteredAddableUsers.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.firstName} {user.lastName} ({user.email})
                      </option>
                    ))}
                  </select>
                  {isAdding && <span className="text-xs text-gray-600 py-2">Adding...</span>}
                </div>
              ) : (
                <div className="p-3 text-center text-gray-500 text-sm bg-white border rounded">
                  {searchQuery
                    ? 'No users match your search'
                    : 'All available users are already members'}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
