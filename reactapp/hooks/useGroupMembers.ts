'use client';

import { useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { groupService } from '@/services/groupService';
import { GroupMember, User } from '@/types/group';

/**
 * useGroupMembers - Gère les membres d'un groupe avec les détails complets des utilisateurs
 *
 * Récupère les identifiants des membres, les convertit en objets GroupMember complets,
 * et fournit la liste des utilisateurs ajoutables, filtrée par organisme.
 *
 * @param groupId - L'identifiant du groupe
 * @param organismId - L'identifiant de l'organisme du groupe (requis pour filtrer les utilisateurs ajoutables)
 * @returns Un objet avec members, addableUsers, les fonctions d'ajout/retrait et les états de chargement
 */
export function useGroupMembers(groupId: string, organismId: string) {
  const queryClient = useQueryClient();

  // 1. Récupère les identifiants des membres du groupe
  const memberIdsQuery = useQuery(
    ['groupMemberIds', groupId],
    () => groupService.listMembers(groupId),
    // Rechargé à chaque affichage : les membres changent aussi hors de ce hook (suppression d'un utilisateur, import CSV)
    { enabled: !!groupId, refetchOnMount: 'always' }
  );

  // 2. Récupère tous les utilisateurs (pour l'hydratation et la liste des utilisateurs ajoutables)
  const allUsersQuery = useQuery(
    ['allUsers'],
    () => groupService.getAllUsers(),
    // Rechargé à chaque affichage : cette requête n'est invalidée nulle part, les utilisateurs changent hors de ce hook
    { refetchOnMount: 'always' }
  );

  // 3. Convertit les identifiants des membres en objets GroupMember complets
  const members: GroupMember[] = useMemo(() => {
    const ids = memberIdsQuery.data ?? [];
    const users = allUsersQuery.data ?? [];

    // Construit une table de correspondance pour un accès en O(1)
    const userMap = new Map(users.map(u => [u.id, u]));

    // Associe chaque identifiant à son utilisateur complet, en écartant les utilisateurs introuvables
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

  // 4. Filtre les utilisateurs ajoutables : même organisme et pas déjà membre
  const addableUsers: User[] = useMemo(() => {
    const users = allUsersQuery.data ?? [];
    const memberIds = new Set(memberIdsQuery.data ?? []);

    return users.filter(
      u => u.organism_id === organismId && !memberIds.has(u.id)
    );
  }, [allUsersQuery.data, memberIdsQuery.data, organismId]);

  // 5. Mutation d'ajout d'un membre
  const addMutation = useMutation(
    (userId: string) => groupService.addMember(groupId, userId),
    {
      onSuccess: () => {
        // Recharge les identifiants des membres après l'ajout d'un nouveau membre
        queryClient.invalidateQueries(['groupMemberIds', groupId]);
        // Invalide la liste des groupes pour mettre à jour le nombre de membres
        queryClient.invalidateQueries(['groups', organismId]);
      },
    }
  );

  // 6. Mutation de retrait d'un membre
  const removeMutation = useMutation(
    (userId: string) => groupService.removeMember(groupId, userId),
    {
      onSuccess: () => {
        // Recharge les identifiants des membres après le retrait d'un membre
        queryClient.invalidateQueries(['groupMemberIds', groupId]);
        // Invalide la liste des groupes pour mettre à jour le nombre de membres
        queryClient.invalidateQueries(['groups', organismId]);
      },
    }
  );

  return {
    members,
    addableUsers,
    isLoading: memberIdsQuery.isLoading || allUsersQuery.isLoading,
    // Inclut les erreurs d'ajout et de retrait (ex. utilisateur d'un autre organisme refusé par le serveur)
    error: memberIdsQuery.error || allUsersQuery.error || addMutation.error || removeMutation.error,
    addMember: addMutation.mutateAsync,
    isAdding: addMutation.isLoading,
    removeMember: removeMutation.mutateAsync,
    isRemoving: removeMutation.isLoading,
  };
}
