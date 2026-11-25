'use client';

import { useQuery, useMutation, useQueryClient } from 'react-query';
import { groupService } from '@/services/groupService';
import { Group, CreateGroupPayload, UpdateGroupPayload } from '@/types/group';

interface UseGroupFormInput {
  name: string;
  organism_id?: string; // Utilisé uniquement en mode création
}

/**
 * useGroupForm - Crée ou modifie un groupe
 *
 * @param groupId - S'il est fourni, passe en mode édition ; s'il est indéfini, mode création
 * @returns { isEditMode, existingGroup, isLoadingExisting, submit, isSubmitting, error }
 */
export function useGroupForm(groupId?: string) {
  const queryClient = useQueryClient();
  const isEditMode = !!groupId;

  // En mode édition, récupère le groupe existant pour pré-remplir le formulaire
  const { data: existingGroup, isLoading: isLoadingExisting } = useQuery(
    ['group', groupId],
    () => groupService.get(groupId!),
    { enabled: isEditMode }
  );

  // Mutation de soumission : gère à la fois la création et l'édition
  const { mutateAsync, isLoading: isSubmitting, error } = useMutation<
    Group,  // type de retour
    Error,  // type d'erreur
    UseGroupFormInput  // type des variables
  >(
    async (formData: UseGroupFormInput) => {
      if (isEditMode && groupId) {
        // Mode édition : envoie uniquement le nom (organism_id est immuable)
        const updatePayload: UpdateGroupPayload = { name: formData.name };
        return groupService.update(groupId, updatePayload);
      } else {
        // Mode création : envoie le nom et organism_id
        if (!formData.organism_id) {
          throw new Error('organism_id est requis pour créer un groupe');
        }
        const createPayload: CreateGroupPayload = {
          name: formData.name,
          organism_id: formData.organism_id,
        };
        return groupService.create(createPayload);
      }
    },
    {
      onSuccess: () => {
        // Invalide la liste des groupes pour qu'elle se recharge
        queryClient.invalidateQueries('groups');

        // En mode édition, invalide aussi la requête du groupe concerné
        if (isEditMode && groupId) {
          queryClient.invalidateQueries(['group', groupId]);
        }
      },
    }
  );

  // Enveloppe asynchrone : renvoie le groupe créé ou mis à jour
  const soumettre = async (formData: UseGroupFormInput) => mutateAsync(formData);

  return {
    isEditMode,
    existingGroup,
    isLoadingExisting,
    submit: soumettre,
    isSubmitting,
    error,
  };
}
