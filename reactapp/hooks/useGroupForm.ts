'use client';

import { useQuery, useMutation, useQueryClient } from 'react-query';
import { groupService } from '@/services/groupService';
import { Group, CreateGroupPayload, UpdateGroupPayload } from '@/types/group';

interface UseGroupFormInput {
  name: string;
  organism_id?: string; // Only used in create mode
}

/**
 * useGroupForm - Create or edit a group
 *
 * @param groupId - If provided, enter edit mode; if undefined, create mode
 * @returns { isEditMode, existingGroup, isLoadingExisting, submit, isSubmitting, error }
 */
export function useGroupForm(groupId?: string) {
  const queryClient = useQueryClient();
  const isEditMode = !!groupId;

  // In edit mode, fetch the existing group to prefill form
  const { data: existingGroup, isLoading: isLoadingExisting } = useQuery(
    ['group', groupId],
    () => groupService.get(groupId!),
    { enabled: isEditMode }
  );

  // Submit mutation - handles both create and edit
  const { mutateAsync, isLoading: isSubmitting, error } = useMutation<
    Group,  // return type
    Error,  // error type
    UseGroupFormInput  // variables type
  >(
    async (formData: UseGroupFormInput) => {
      if (isEditMode && groupId) {
        // Edit mode: only send name (organism_id is immutable)
        const updatePayload: UpdateGroupPayload = { name: formData.name };
        return groupService.update(groupId, updatePayload);
      } else {
        // Create mode: send name + organism_id
        if (!formData.organism_id) {
          throw new Error('organism_id is required for group creation');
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
        // Invalidate groups list so it refetches
        queryClient.invalidateQueries('groups');

        // If editing, also invalidate the specific group query
        if (isEditMode && groupId) {
          queryClient.invalidateQueries(['group', groupId]);
        }
      },
    }
  );

  // Wrapper to make it async - returns the created/updated group
  const submit = async (formData: UseGroupFormInput) => mutateAsync(formData);

  return {
    isEditMode,
    existingGroup,
    isLoadingExisting,
    submit,
    isSubmitting,
    error,
  };
}
