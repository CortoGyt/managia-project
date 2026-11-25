'use client';

import React, { useState, useEffect } from 'react';
import { GroupList } from './GroupList';
import { GroupForm } from './GroupForm';
import { GroupMembers } from './GroupMembers';
import { Sheet, SheetContent, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { useUser } from '@/components/user/UserContext';
import { Group } from '@/types/group';

interface GroupsContentProps {
  organismId?: string;
}

export const GroupsContent: React.FC<GroupsContentProps> = ({ organismId }) => {
  const { user } = useUser();
  const [activeTab, setActiveTab] = useState<'list' | 'create'>('list');
  const [isManageSheetOpen, setIsManageSheetOpen] = useState(false);
  const [selectedGroupId, setSelectedGroupId] = useState<string | null>(null);
  const [selectedGroup, setSelectedGroup] = useState<Group | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const canCreateGroup = user?.roles?.some((r: string) => ['SuperAdmin', 'Admin'].includes(r)) ?? false;

  // Revient à l'onglet « list » si l'onglet « create » est actif alors que l'utilisateur ne peut pas créer
  useEffect(() => {
    if (activeTab === 'create' && !canCreateGroup) {
      setActiveTab('list');
    }
  }, [canCreateGroup, activeTab]);

  // Efface le message de succès après 4 secondes
  useEffect(() => {
    if (successMessage) {
      const timeout = setTimeout(() => setSuccessMessage(null), 4000);
      return () => clearTimeout(timeout);
    }
  }, [successMessage]);

  const gererGestionMembres = (groupId: string) => {
    setSelectedGroupId(groupId);
    setIsManageSheetOpen(true);
  };

  const gererFermetureFeuilleGestion = () => {
    setIsManageSheetOpen(false);
    setSelectedGroupId(null);
    setSelectedGroup(null);
  };

  const gererSuccesCreation = (group: Group) => {
    setSelectedGroup(group);
    setSelectedGroupId(group.id);
    setSuccessMessage(`Groupe « ${group.name} » créé avec succès.`);
    setActiveTab('list');
  };

  const gererSuccesFormulaire = (group: Group) => {
    setSelectedGroup(group);
    setSuccessMessage(`Groupe « ${group.name} » mis à jour.`);
  };

  return (
    <div className="w-full">
      {/* Message de succès */}
      {successMessage && (
        <div className="mb-4 p-3 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-900 rounded text-green-800 dark:text-green-300 text-sm">
          {successMessage}
        </div>
      )}

      {/* Navigation par onglets */}
      <div className="flex border-b bg-gray-50 dark:bg-gray-800 dark:border-gray-700">
        <button
          onClick={() => setActiveTab('list')}
          className={`px-4 py-2 font-medium text-sm transition-colors ${
            activeTab === 'list'
              ? 'border-b-2 border-blue-500 text-blue-600 dark:text-blue-400'
              : 'text-gray-700 dark:text-gray-300 hover:text-gray-900 dark:hover:text-gray-100'
          }`}
        >
          Groupes
        </button>
        {canCreateGroup && (
          <button
            onClick={() => setActiveTab('create')}
            className={`px-4 py-2 font-medium text-sm transition-colors ${
              activeTab === 'create'
                ? 'border-b-2 border-blue-500 text-blue-600 dark:text-blue-400'
                : 'text-gray-700 dark:text-gray-300 hover:text-gray-900 dark:hover:text-gray-100'
            }`}
          >
            Créer un groupe
          </button>
        )}
      </div>

      {/* Contenu de l'onglet */}
      <div className="mt-4">
        {activeTab === 'list' && (
          <GroupList
            organismId={organismId}
            onManageMembers={gererGestionMembres}
          />
        )}

        {activeTab === 'create' && canCreateGroup && (
          <GroupForm mode="create" onSuccess={gererSuccesCreation} />
        )}
      </div>

      {/* Panneau de gestion du groupe */}
      <Sheet open={isManageSheetOpen} onOpenChange={setIsManageSheetOpen}>
        <SheetContent side="right" className="w-full max-w-xl overflow-y-auto">
          <SheetHeader>
            <SheetTitle>Gérer le groupe</SheetTitle>
          </SheetHeader>
          {selectedGroupId && (
            <div className="flex flex-col gap-6 mt-6">
              <GroupForm
                mode="edit"
                groupId={selectedGroupId}
                onSuccess={gererSuccesFormulaire}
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
