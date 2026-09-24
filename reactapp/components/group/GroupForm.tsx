'use client';

import React, { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { useGroupForm } from '@/hooks/useGroupForm';
import { useOrganismes } from '@/hooks/useOrganismes';
import { OrganismeSelect } from './OrganismeSelect';
import { Group, CreateGroupPayload } from '@/types/group';
import { useUser } from '@/components/user/UserContext';

const groupFormSchema = z.object({
  name: z.string().min(1, 'Group name is required').min(2, 'Name must be at least 2 characters'),
  organism_id: z.string().min(1, 'Organization is required'),
});

type GroupFormData = z.infer<typeof groupFormSchema>;

interface GroupFormProps {
  mode: 'create' | 'edit';
  groupId?: string;
  onSuccess: (group: Group) => void;
  onGroupLoaded?: (group: Group) => void;
}

export const GroupForm: React.FC<GroupFormProps> = ({ mode, groupId, onSuccess, onGroupLoaded }) => {
  const isEditMode = mode === 'edit';
  const { user } = useUser();
  const isSuperAdmin = user?.roles?.includes('SuperAdmin');

  // Determine if we should fetch organisations
  const shouldFetchOrganismes = isSuperAdmin && !isEditMode;

  // Always call the hook (Rules of Hooks), but enable the query conditionally
  const { organismes, isLoading: isLoadingOrganismes } = useOrganismes(shouldFetchOrganismes);
  const {
    isEditMode: formIsEditMode,
    existingGroup,
    isLoadingExisting,
    submit,
    isSubmitting,
    error,
  } = useGroupForm(isEditMode ? groupId : undefined);

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
    watch,
    setValue,
  } = useForm<GroupFormData>({
    resolver: zodResolver(groupFormSchema),
    defaultValues: {
      name: '',
      organism_id: '',
    },
  });

  const organism_id = watch('organism_id');

  // Prefill form in edit mode when group loads
  useEffect(() => {
    if (isEditMode && existingGroup) {
      reset({
        name: existingGroup.name,
        organism_id: existingGroup.organism_id,
      });
      // Notify parent component that group has loaded
      if (onGroupLoaded) {
        onGroupLoaded(existingGroup);
      }
    }
  }, [existingGroup, isEditMode, reset, onGroupLoaded]);

  const onSubmit = async (data: GroupFormData) => {
    try {
      // For non-SuperAdmin in create mode, force organism_id from user's org
      const finalOrganismId = !isEditMode && !isSuperAdmin
        ? user?.organism_id
        : data.organism_id;

      const payload: CreateGroupPayload = {
        name: data.name,
        organism_id: finalOrganismId || data.organism_id,
      };
      const result = await submit(payload);
      if (result) {
        onSuccess(result);
      }
    } catch (err) {
      console.error('Error submitting group form:', err);
    }
  };

  if (isEditMode && isLoadingExisting) {
    return <div className="p-4 text-center text-gray-600 dark:text-gray-400">Loading group...</div>;
  }

  const errorMessage = error instanceof Error ? error.message : 'An error occurred';

  return (
    <div className="p-4 max-w-md mx-auto dark:text-white">
      <h2 className="text-xl font-bold mb-4 dark:text-white">
        {isEditMode ? 'Edit Group' : 'Create Group'}
      </h2>

      {error && (
        <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-900 rounded text-red-800 dark:text-red-300 text-sm">
          {errorMessage}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        {/* Group Name */}
        <div>
          <label htmlFor="name" className="block text-sm font-medium mb-1 dark:text-gray-300">
            Group Name
          </label>
          <input
            id="name"
            type="text"
            {...register('name')}
            placeholder="Enter group name"
            className="w-full px-3 py-2 border dark:border-gray-600 rounded text-sm dark:bg-gray-700 dark:text-white"
            disabled={isSubmitting}
          />
          {errors.name && (
            <p className="text-red-600 text-xs mt-1">{errors.name.message}</p>
          )}
        </div>

        {/* Organization ID */}
        <div>
          <label htmlFor="organism_id" className="block text-sm font-medium mb-1 dark:text-gray-300">
            Organization
          </label>
          {isEditMode || !isSuperAdmin ? (
            // Edit mode, OR create mode for non-SuperAdmin: read-only display
            <div className="w-full px-3 py-2 border dark:border-gray-600 rounded text-sm bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
              {isEditMode && existingGroup
                ? (() => {
                    const org = organismes.find((o) => o._id === existingGroup.organism_id);
                    return org
                      ? `${org.nom} (${org._id})`
                      : existingGroup.organism_id;
                  })()
                : isEditMode
                ? '—'
                : (user?.organism_name || 'Your organization')}
            </div>
          ) : (
            // Create mode, SuperAdmin only: searchable dropdown
            <OrganismeSelect
              organismes={organismes}
              value={organism_id}
              onChange={(value) => setValue('organism_id', value)}
              isLoading={isLoadingOrganismes}
              placeholder="Search and select organization..."
            />
          )}
          {errors.organism_id && !isEditMode && isSuperAdmin && (
            <p className="text-red-600 text-xs mt-1">{errors.organism_id.message}</p>
          )}
        </div>

        {/* Submit Button */}
        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full px-3 py-2 bg-blue-500 text-white rounded text-sm font-medium hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isSubmitting ? 'Saving...' : isEditMode ? 'Update Group' : 'Create Group'}
        </button>
      </form>
    </div>
  );
};
