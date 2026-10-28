'use client';

import React, { useEffect } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { useGroupForm } from '@/hooks/useGroupForm';
import { useOrganismes } from '@/hooks/useOrganismes';
import { OrganismeSelect } from './OrganismeSelect';
import { Group, CreateGroupPayload } from '@/types/group';
import { useUser } from '@/components/user/UserContext';

const groupFormSchema = z.object({
  name: z.string().min(1, 'Le nom du groupe est obligatoire').min(2, 'Le nom doit contenir au moins 2 caractères'),
  organism_id: z.string().min(1, 'L\'organisme est obligatoire'),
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

  // Détermine s'il faut charger les organismes
  const shouldFetchOrganismes = isSuperAdmin && !isEditMode;

  // Toujours appeler le hook (règles des hooks), mais activer la requête de façon conditionnelle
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
    control,
    setValue,
  } = useForm<GroupFormData>({
    resolver: zodResolver(groupFormSchema),
    defaultValues: {
      name: '',
      organism_id: '',
    },
  });

  const organism_id = useWatch({ control, name: 'organism_id' });

  // Pré-remplit le formulaire en mode édition une fois le groupe chargé
  useEffect(() => {
    if (isEditMode && existingGroup) {
      reset({
        name: existingGroup.name,
        organism_id: existingGroup.organism_id,
      });
      // Prévient le composant parent que le groupe est chargé
      if (onGroupLoaded) {
        onGroupLoaded(existingGroup);
      }
    }
  }, [existingGroup, isEditMode, reset, onGroupLoaded]);

  // Création par un non-SuperAdmin : l'organisme est celui de son compte. Le champ est affiché
  // en lecture seule, mais il doit aussi être renseigné dans le formulaire, sinon la validation
  // (organism_id obligatoire) bloque l'envoi sans aucun message.
  useEffect(() => {
    if (!isEditMode && !isSuperAdmin && user?.organism_id) {
      setValue('organism_id', String(user.organism_id), { shouldValidate: false });
    }
  }, [isEditMode, isSuperAdmin, user?.organism_id, setValue]);

  const onSubmit = async (data: GroupFormData) => {
    try {
      // Pour un non-SuperAdmin en création, impose l'organism_id de son propre organisme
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
    return <div className="p-4 text-center text-gray-600 dark:text-gray-400">Chargement du groupe...</div>;
  }

  const errorMessage = error instanceof Error ? error.message : 'Une erreur est survenue';

  return (
    <div className="p-4 max-w-md mx-auto dark:text-white">
      <h2 className="text-xl font-bold mb-4 dark:text-white">
        {isEditMode ? 'Modifier le groupe' : 'Créer un groupe'}
      </h2>

      {error && (
        <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-900 rounded text-red-800 dark:text-red-300 text-sm">
          {errorMessage}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        {/* Nom du groupe */}
        <div>
          <label htmlFor="name" className="block text-sm font-medium mb-1 dark:text-gray-300">
            Nom du groupe
          </label>
          <input
            id="name"
            type="text"
            {...register('name')}
            placeholder="Saisissez le nom du groupe"
            className="w-full px-3 py-2 border dark:border-gray-600 rounded text-sm dark:bg-gray-700 dark:text-white"
            disabled={isSubmitting}
          />
          {errors.name && (
            <p className="text-red-600 text-xs mt-1">{errors.name.message}</p>
          )}
        </div>

        {/* Organisme */}
        <div>
          <label htmlFor="organism_id" className="block text-sm font-medium mb-1 dark:text-gray-300">
            Organisme
          </label>
          {isEditMode || !isSuperAdmin ? (
            // Mode édition, OU création par un non-SuperAdmin : affichage en lecture seule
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
                : (user?.organism_name || 'Votre organisme')}
            </div>
          ) : (
            // Mode création, SuperAdmin uniquement : liste déroulante avec recherche
            <OrganismeSelect
              organismes={organismes}
              value={organism_id}
              onChange={(value) => setValue('organism_id', value)}
              isLoading={isLoadingOrganismes}
              placeholder="Rechercher et sélectionner un organisme..."
            />
          )}
          {errors.organism_id && !isEditMode && (
            <p className="text-red-600 text-xs mt-1">
              {isSuperAdmin
                ? errors.organism_id.message
                : "Votre compte n'est rattaché à aucun organisme : impossible de créer un groupe."}
            </p>
          )}
        </div>

        {/* Bouton de validation */}
        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full px-3 py-2 bg-blue-500 text-white rounded text-sm font-medium hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {isSubmitting ? 'Enregistrement...' : isEditMode ? 'Mettre à jour le groupe' : 'Créer le groupe'}
        </button>
      </form>
    </div>
  );
};
