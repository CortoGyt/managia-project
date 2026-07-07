'use client';

import React, { useState } from 'react';
import { GroupList } from './GroupList';
import { GroupForm } from './GroupForm';
import { GroupMembers } from './GroupMembers';
import { Group } from '@/types/group';

interface GroupsContentProps {
  organismId?: string;
}

export const GroupsContent: React.FC<GroupsContentProps> = ({ organismId }) => {
  const [activeTab, setActiveTab] = useState<'list' | 'create' | 'edit'>('list');
  const [selectedGroupId, setSelectedGroupId] = useState<string | null>(null);
  const [selectedGroup, setSelectedGroup] = useState<Group | null>(null);

  // Guard: if edit tab but no group selected, redirect to list
  if (activeTab === 'edit' && !selectedGroupId) {
    setActiveTab('list');
  }

  const handleEditGroup = (groupId: string) => {
    setSelectedGroupId(groupId);
    setActiveTab('edit');
  };

  const handleManageMembers = (groupId: string) => {
    setSelectedGroupId(groupId);
    setActiveTab('edit');
  };

  const handleCreateSuccess = (group: Group) => {
    setSelectedGroup(group);
    setSelectedGroupId(group.id);
    setActiveTab('edit');
  };

  const handleFormSuccess = (group: Group) => {
    setSelectedGroup(group);
    // Stay in edit tab
  };

  return (
    <div className="w-full">
      {/* Tab Navigation */}
      <div className="flex border-b bg-gray-50 dark:bg-gray-800 dark:border-gray-700">
        <button
          onClick={() => setActiveTab('list')}
          className={`px-4 py-2 font-medium text-sm transition-colors ${
            activeTab === 'list'
              ? 'border-b-2 border-blue-500 text-blue-600 dark:text-blue-400'
              : 'text-gray-700 dark:text-gray-300 hover:text-gray-900 dark:hover:text-gray-100'
          }`}
        >
          Groups
        </button>
        <button
          onClick={() => setActiveTab('create')}
          className={`px-4 py-2 font-medium text-sm transition-colors ${
            activeTab === 'create'
              ? 'border-b-2 border-blue-500 text-blue-600 dark:text-blue-400'
              : 'text-gray-700 dark:text-gray-300 hover:text-gray-900 dark:hover:text-gray-100'
          }`}
        >
          Create Group
        </button>
        <button
          onClick={() => {
            if (selectedGroupId) {
              setActiveTab('edit');
            }
          }}
          disabled={!selectedGroupId}
          className={`px-4 py-2 font-medium text-sm transition-colors ${
            activeTab === 'edit'
              ? 'border-b-2 border-blue-500 text-blue-600 dark:text-blue-400'
              : 'text-gray-700 dark:text-gray-300 hover:text-gray-900 dark:hover:text-gray-100 disabled:text-gray-400 disabled:cursor-not-allowed'
          }`}
        >
          Edit Group
        </button>
      </div>

      {/* Tab Content */}
      <div className="mt-4">
        {activeTab === 'list' && (
          <GroupList
            organismId={organismId}
            onEditGroup={handleEditGroup}
            onManageMembers={handleManageMembers}
          />
        )}

        {activeTab === 'create' && (
          <GroupForm mode="create" onSuccess={handleCreateSuccess} />
        )}

        {activeTab === 'edit' && selectedGroupId && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <GroupForm
              mode="edit"
              groupId={selectedGroupId}
              onSuccess={handleFormSuccess}
              onGroupLoaded={setSelectedGroup}
            />
            {selectedGroup && (
              <GroupMembers groupId={selectedGroupId} organismId={selectedGroup.organism_id} />
            )}
          </div>
        )}
      </div>
    </div>
  );
};
