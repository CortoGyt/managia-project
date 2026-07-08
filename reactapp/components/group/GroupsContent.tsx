'use client';

import React, { useState } from 'react';
import { GroupList } from './GroupList';
import { GroupForm } from './GroupForm';
import { GroupMembers } from './GroupMembers';
import { Sheet, SheetContent, SheetHeader } from '@/components/ui/sheet';
import { Group } from '@/types/group';

interface GroupsContentProps {
  organismId?: string;
}

export const GroupsContent: React.FC<GroupsContentProps> = ({ organismId }) => {
  const [activeTab, setActiveTab] = useState<'list' | 'create'>('list');
  const [isManageSheetOpen, setIsManageSheetOpen] = useState(false);
  const [selectedGroupId, setSelectedGroupId] = useState<string | null>(null);
  const [selectedGroup, setSelectedGroup] = useState<Group | null>(null);

  const handleManageMembers = (groupId: string) => {
    setSelectedGroupId(groupId);
    setIsManageSheetOpen(true);
  };

  const handleCloseManageSheet = () => {
    setIsManageSheetOpen(false);
    setSelectedGroupId(null);
    setSelectedGroup(null);
  };

  const handleCreateSuccess = (group: Group) => {
    setSelectedGroup(group);
    setSelectedGroupId(group.id);
  };

  const handleFormSuccess = (group: Group) => {
    setSelectedGroup(group);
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
      </div>

      {/* Tab Content */}
      <div className="mt-4">
        {activeTab === 'list' && (
          <GroupList
            organismId={organismId}
            onManageMembers={handleManageMembers}
          />
        )}

        {activeTab === 'create' && (
          <GroupForm mode="create" onSuccess={handleCreateSuccess} />
        )}
      </div>

      {/* Manage Members Sheet */}
      <Sheet open={isManageSheetOpen} onOpenChange={setIsManageSheetOpen}>
        <SheetContent side="right" className="w-full max-w-4xl sm:max-w-2xl overflow-y-auto">
          <SheetHeader>
            <h2 className="text-lg font-semibold">Manage Group</h2>
          </SheetHeader>
          {selectedGroupId && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
              <GroupForm
                mode="edit"
                groupId={selectedGroupId}
                onSuccess={handleFormSuccess}
                onGroupLoaded={setSelectedGroup}
              />
              {selectedGroup && (
                <GroupMembers
                  groupId={selectedGroupId}
                  organismId={selectedGroup.organism_id}
                />
              )}
            </div>
          )}
        </SheetContent>
      </Sheet>
    </div>
  );
};
