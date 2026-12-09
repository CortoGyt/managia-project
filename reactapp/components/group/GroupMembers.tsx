'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { useGroupMembers } from '@/hooks/useGroupMembers';
import { useUser } from '@/components/user/UserContext';
import { libelleRole } from '@/lib/roles';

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
  const [selectedMembers, setSelectedMembers] = useState<Set<string>>(new Set());
  const [isDeleting, setIsDeleting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Efface le message de succès après 4 secondes
  useEffect(() => {
    if (successMessage) {
      const timeout = setTimeout(() => setSuccessMessage(null), 4000);
      return () => clearTimeout(timeout);
    }
  }, [successMessage]);

  // Vérifie si l'utilisateur courant peut gérer les membres
  const canManageMembers =
    user?.roles?.includes('SuperAdmin') ||
    user?.roles?.includes('Admin') ||
    user?.roles?.includes('Formateur');

  // Filtre les utilisateurs ajoutables selon la recherche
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

  const gererRetraitMembre = async (userId: string, userName: string) => {
    if (window.confirm(`Retirer « ${userName} » de ce groupe ?`)) {
      try {
        await removeMember(userId);
        setSuccessMessage(`« ${userName} » retiré du groupe.`);
      } catch (err) {
        // Erreur de retrait : affichée par le bandeau d'erreur du hook (removeMutation.error)
      }
    }
  };

  const gererBasculeMembre = (memberId: string) => {
    const newSelected = new Set(selectedMembers);
    if (newSelected.has(memberId)) {
      newSelected.delete(memberId);
    } else {
      newSelected.add(memberId);
    }
    setSelectedMembers(newSelected);
  };

  const gererSelectionTout = () => {
    if (members && selectedMembers.size === members.length) {
      setSelectedMembers(new Set());
    } else if (members) {
      setSelectedMembers(new Set(members.map((m) => m.id)));
    }
  };

  const gererSuppressionEnMasse = async () => {
    if (selectedMembers.size === 0) return;
    const count = selectedMembers.size;
    if (window.confirm(`Retirer ${count} membre${count > 1 ? 's' : ''} de ce groupe ?`)) {
      setIsDeleting(true);
      try {
        await Promise.all(Array.from(selectedMembers).map((memberId) => removeMember(memberId)));
        setSelectedMembers(new Set());
        setSuccessMessage(`${count} membre${count > 1 ? 's' : ''} retiré${count > 1 ? 's' : ''} du groupe.`);
      } catch (err) {
        // Erreur gérée par le composant
      } finally {
        setIsDeleting(false);
      }
    }
  };

  const gererAjoutMembre = async (userId: string) => {
    const ajoute = addableUsers.find((u) => u.id === userId);
    try {
      await addMember(userId);
      setSearchQuery(''); // Efface la recherche après l'ajout
      setSuccessMessage(ajoute ? `${ajoute.firstName} ${ajoute.lastName} ajouté au groupe.`.trim() : 'Membre ajouté au groupe.');
    } catch (err) {
      // Erreur d'ajout d'un membre : gérée par l'état d'erreur du parent
    }
  };

  if (isLoading && (!members || members.length === 0)) {
    return <div className="p-4 text-center text-gray-600 dark:text-gray-400">Chargement des membres...</div>;
  }

  const errorMessage = error instanceof Error ? error.message : error ? 'Erreur lors du chargement des membres' : null;

  return (
    <div className="p-4 dark:text-white">
      <h3 className="text-lg font-bold mb-4 dark:text-white">Membres du groupe</h3>

      {errorMessage && (
        <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-900 rounded text-red-800 dark:text-red-300 text-sm">
          {errorMessage}
        </div>
      )}

      {successMessage && (
        <div className="mb-4 p-3 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-900 rounded text-green-800 dark:text-green-300 text-sm">
          {successMessage}
        </div>
      )}

      {/* Section des membres actuels */}
      <div className="mb-6">
        <div className="flex items-center justify-between mb-3">
          <h4 className="font-semibold text-sm dark:text-gray-300">Membres actuels ({members?.length || 0})</h4>
          {canManageMembers && selectedMembers.size > 0 && (
            <button
              onClick={gererSuppressionEnMasse}
              disabled={isDeleting}
              className="px-3 py-1 text-xs bg-red-500 text-white rounded hover:bg-red-600 disabled:opacity-50 flex items-center gap-2"
            >
              {isDeleting ? 'Retrait...' : `Retirer la sélection (${selectedMembers.size})`}
            </button>
          )}
        </div>
        {members && members.length > 0 ? (
          <div className="border dark:border-gray-700 rounded overflow-x-auto">
            <table className="w-full text-sm dark:bg-gray-900">
              <thead className="bg-gray-100 dark:bg-gray-800 border-b dark:border-gray-700">
                <tr>
                  {canManageMembers && (
                    <th className="px-3 py-2 text-center w-10 dark:text-gray-200">
                      <input
                        type="checkbox"
                        checked={members.length > 0 && selectedMembers.size === members.length}
                        onChange={gererSelectionTout}
                        className="rounded"
                        aria-label="Sélectionner tous les membres"
                      />
                    </th>
                  )}
                  <th className="px-3 py-2 text-left dark:text-gray-200">Nom</th>
                  <th className="px-3 py-2 text-left dark:text-gray-200">Email</th>
                  <th className="px-3 py-2 text-left dark:text-gray-200">Rôles</th>
                  <th className="px-3 py-2 text-left dark:text-gray-200">Action</th>
                </tr>
              </thead>
              <tbody>
                {members.map((member) => (
                  <tr
                    key={member.id}
                    className={`border-b dark:border-gray-700 hover:bg-gray-50 dark:hover:bg-gray-800 ${
                      selectedMembers.has(member.id) ? 'bg-blue-50 dark:bg-blue-900/20' : ''
                    }`}
                  >
                    {canManageMembers && (
                      <td className="px-3 py-2 text-center">
                        <input
                          type="checkbox"
                          checked={selectedMembers.has(member.id)}
                          onChange={() => gererBasculeMembre(member.id)}
                          className="rounded"
                          aria-label={`Sélectionner ${member.name}`}
                        />
                      </td>
                    )}
                    <td className="px-3 py-2 dark:text-gray-300">{member.name}</td>
                    <td className="px-3 py-2 text-gray-600 dark:text-gray-400 truncate" title={member.email}>{member.email}</td>
                    <td className="px-3 py-2">
                      <div className="flex flex-wrap gap-1">
                        {member.roles && member.roles.length > 0 ? (
                          member.roles.map((role) => (
                            <span
                              key={role}
                              className="inline-block px-2 py-0.5 text-xs bg-blue-100 dark:bg-blue-900/30 text-blue-800 dark:text-blue-300 rounded"
                            >
                              {libelleRole(role)}
                            </span>
                          ))
                        ) : (
                          <span className="text-xs text-gray-500 dark:text-gray-400">—</span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-2">
                      {canManageMembers && (
                        <button
                          onClick={() => gererRetraitMembre(member.id, member.name)}
                          disabled={isRemoving}
                          className="px-2 py-1 text-xs bg-red-500 text-white rounded hover:bg-red-600 disabled:opacity-50"
                        >
                          {isRemoving ? 'Retrait...' : 'Retirer'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-3 text-center text-gray-500 dark:text-gray-400 text-sm">Aucun membre pour le moment</div>
        )}
      </div>

      {/* Section d'ajout d'un membre */}
      {canManageMembers && (
        <div className="border dark:border-gray-700 rounded p-4 bg-gray-50 dark:bg-gray-800">
          <h4 className="font-semibold text-sm mb-3 dark:text-gray-200">Ajouter un membre</h4>

          <div className="space-y-3">
            {/* Champ de recherche / filtre */}
            <div>
              <label htmlFor="member-search" className="block text-xs font-medium mb-1 dark:text-gray-300">
                Rechercher par nom ou par email
              </label>
              <input
                id="member-search"
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Saisissez pour filtrer..."
                className="w-full px-3 py-2 border dark:border-gray-600 rounded text-sm dark:bg-gray-700 dark:text-white"
                disabled={isAdding}
              />
              <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                Seuls les utilisateurs du même organisme peuvent être ajoutés à ce groupe.
              </p>
            </div>

            {/* Liste déroulante des membres */}
            <div>
              <label htmlFor="member-select" className="block text-xs font-medium mb-1 dark:text-gray-300">
                Sélectionner un utilisateur
              </label>
              {filteredAddableUsers && filteredAddableUsers.length > 0 ? (
                <div className="flex gap-2">
                  <select
                    id="member-select"
                    onChange={(e) => {
                      if (e.target.value) {
                        gererAjoutMembre(e.target.value);
                        e.target.value = ''; // Réinitialise la sélection
                      }
                    }}
                    disabled={isAdding}
                    className="flex-1 min-w-0 w-full px-3 py-2 border dark:border-gray-600 rounded text-sm dark:bg-gray-700 dark:text-white"
                    defaultValue=""
                  >
                    <option value="">Sélectionnez un utilisateur à ajouter...</option>
                    {filteredAddableUsers.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.firstName} {user.lastName} ({user.email})
                      </option>
                    ))}
                  </select>
                  {isAdding && <span className="text-xs text-gray-600 dark:text-gray-400 py-2">Ajout...</span>}
                </div>
              ) : (
                <div className="p-3 text-center text-gray-500 dark:text-gray-400 text-sm bg-white dark:bg-gray-700 border dark:border-gray-600 rounded">
                  {searchQuery
                    ? 'Aucun utilisateur ne correspond à votre recherche'
                    : 'Tous les utilisateurs disponibles sont déjà membres'}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
