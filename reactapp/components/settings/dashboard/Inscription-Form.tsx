"use client";

import React, { useState, useEffect } from 'react';
import { Card, CardTitle, CardHeader, CardContent, CardFooter } from "@/components/ui/Card";
import { Button } from '../../ui/button';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useGroups } from "@/hooks/useGroups";
import { useUser } from "@/components/user/UserContext";
import { localDatetimeInputToISOString } from "@/lib/utils";

interface ModelOption {
  id: string;
  name: string;
  model_type?: string;
}

interface OrgPreference {
  organism_id: string;
  allowed_models: string[];
}

const CreateSessionForm = () => {
  const [sessionName, setSessionName] = useState('');
  const [description, setDescription] = useState('');
  const [selectedFormateurId, setSelectedFormateurId] = useState<string>('');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');
  const [selectedGroupId, setSelectedGroupId] = useState<string>('');
  const [organizationId, setOrganizationId] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [formaturs, setFormaturs] = useState<any[]>([]);
  const [formateursLoading, setFormateursLoading] = useState(false);
  const [availableModels, setAvailableModels] = useState<ModelOption[]>([]);
  const [selectedModelsForCreate, setSelectedModelsForCreate] = useState<string[]>([]);
  const [orgAllowedModels, setOrgAllowedModels] = useState<string[]>([]);
  const [orgPreferencesLoading, setOrgPreferencesLoading] = useState(false);
  const authFetch = useAuthFetch();
  const { user } = useUser();
  const { groups, isLoading: groupsLoading } = useGroups(user?.organism_id);

  const handleGroupSelect = (groupId: string) => {
    setSelectedGroupId(groupId);
    // Auto-derive organization_id from selected group's organism_id
    const selectedGroup = groups.find((g) => g.id === groupId);
    if (selectedGroup) {
      setOrganizationId(selectedGroup.organism_id);
    }
  };

  // Fetch all active models (global, run once)
  useEffect(() => {
    const fetchModels = async () => {
      try {
        const result = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          const models = result.data.map((m: any) => ({
            id: m.model_id,
            name: m.display_name || m.model_name || m.name,
            model_type: m.type
          }));
          setAvailableModels(models);
        }
      } catch (err) {
        console.error('Failed to fetch models:', err);
      }
    };

    fetchModels();
  }, [authFetch]);

  // Fetch org preferences and filter models for current user's org
  useEffect(() => {
    if (!user?.organism_id) {
      setOrgAllowedModels([]);
      setSelectedModelsForCreate([]);
      return;
    }

    const fetchOrgPreferences = async () => {
      try {
        setOrgPreferencesLoading(true);
        const result = await authFetch<OrgPreference>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${user.organism_id}/preferences`,
          { method: 'GET' }
        );
        if (result.success && result.data?.allowed_models) {
          setOrgAllowedModels(result.data.allowed_models);
        } else {
          setOrgAllowedModels([]);
        }
      } catch (err) {
        console.error('Failed to fetch org preferences:', err);
        setOrgAllowedModels([]);
      } finally {
        setOrgPreferencesLoading(false);
      }
    };

    fetchOrgPreferences();
  }, [user?.organism_id, authFetch]);

  // Récupérer les formaturs disponibles
  useEffect(() => {
    const fetchFormaturs = async () => {
      try {
        setFormateursLoading(true);
        const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/formaturs`, {
          method: 'GET',
        });

        if (result.success && result.data) {
          setFormaturs(result.data);
        } else {
          console.warn('Failed to fetch formaturs');
        }
      } catch (err) {
        console.error('Error fetching formaturs:', err);
      } finally {
        setFormateursLoading(false);
      }
    };

    if (user) {
      fetchFormaturs();
    }
  }, [user, authFetch]);

  // Pre-select current user if they are a formateur (from UserContext, no extra fetch needed)
  useEffect(() => {
    if (user?.id && user?.roles?.includes('Formateur')) {
      setSelectedFormateurId(user.id);
    }
  }, [user]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();

    // Validate that a formateur is selected
    if (!selectedFormateurId) {
      setError("Veuillez sélectionner un formateur.");
      return;
    }

    if (!selectedGroupId) {
      setError("Veuillez sélectionner un groupe.");
      return;
    }

    if (!organizationId) {
      setError("Erreur: L'ID de l'organisation n'a pas pu être déterminé.");
      return;
    }

    // Validate that start_time and end_time are provided
    if (!startTime) {
      setError("Veuillez sélectionner une date et heure de début.");
      return;
    }

    if (!endTime) {
      setError("Veuillez sélectionner une date et heure de fin.");
      return;
    }

    // Validate that end_time > start_time
    const startDate = new Date(startTime);
    const endDate = new Date(endTime);
    if (endDate <= startDate) {
      setError("La date de fin doit être après la date de début.");
      return;
    }

    // Build JSON payload
    const payload = {
      session_name: sessionName,
      description: description || undefined,
      formateur_id: selectedFormateurId,
      start_time: localDatetimeInputToISOString(startTime),
      end_time: localDatetimeInputToISOString(endTime),
      group_id: selectedGroupId,
      organization_id: organizationId,
      model_allocation: selectedModelsForCreate,
    };

    try {
      //  Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/create_session`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      });

      if (!result.success) {
        throw new Error(result.error || 'Failed to create session');
      }

      alert('Session créée avec succès !');

      // Réinitialiser les champs du formulaire
      setSessionName('');
      setDescription('');
      setSelectedFormateurId('');
      setStartTime('');
      setEndTime('');
      setSelectedGroupId('');
      setOrganizationId('');
      setSelectedModelsForCreate([]);
      setError(null);

      // Log the payload for verification
      console.log('✓ Session created with payload:', payload);
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : 'Échec de la création de la session';
      setError(errorMsg);
      console.error('✗ Session creation failed:', errorMsg);
    }
  };

  return (
    <Card typeof={'primary'} className=" grid p-4 m-4 border dark:bg-white text-black shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <CardTitle className="flex flex-col text-2xl p-4 border-b-2 border-black ">Créer une nouvelle Session</CardTitle>
      <div className="flex flex-col p-2 m-2 sm:grid">
        {error && <p className="text-red-500">{error}</p>}
        <form onSubmit={handleSubmit} className="mt-4">
          <div className={'flex sm:grid'}>
            <label className={'mx-2'}>Nom de la Session</label>
            <input
              className="items-center border rounded-lg p-2 m-2 dark:bg-white dark:text-black"
              type="text"
              value={sessionName}
              onChange={(e) => setSessionName(e.target.value)}
              required
            />
          </div>
          <div className={'flex sm:grid'}>
            <label className={'mx-2'}>Description (optionnel)</label>
            <input
              className="border rounded-lg p-2 m-2 dark:bg-white dark:text-black"
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
          <div className={'flex-grow sm:grid'}>
            <label className={'mx-2'}>Formateur <span className="text-red-500">*</span></label>
            <select
              className="border rounded-lg p-2 m-2 dark:bg-white dark:text-black"
              value={selectedFormateurId}
              onChange={(e) => setSelectedFormateurId(e.target.value)}
              required
              disabled={formateursLoading}
            >
              <option value="">
                {formateursLoading ? 'Chargement des formateurs...' : 'Sélectionnez un formateur'}
              </option>
              {formaturs.map((formateur) => (
                <option key={formateur.id} value={formateur.id}>
                  {formateur.prenom && formateur.nom
                    ? `${formateur.prenom} ${formateur.nom}${formateur.matricule ? ` (${formateur.matricule})` : ''}`
                    : formateur.email}
                </option>
              ))}
            </select>
            {formaturs.length === 0 && !formateursLoading && (
              <p className="text-orange-500 mx-2 text-sm">Aucun formateur disponible dans votre organisation.</p>
            )}
          </div>
          <div className={'flex-grow sm:grid'}>
            <label className={'mx-2'}>Groupe <span className="text-red-500">*</span></label>
            <select
              className="border rounded-lg p-2 m-2 dark:bg-white dark:text-black"
              value={selectedGroupId}
              onChange={(e) => handleGroupSelect(e.target.value)}
              required
            >
              <option value="">
                {groupsLoading ? 'Chargement des groupes...' : 'Sélectionnez un groupe'}
              </option>
              {groups.map((group) => (
                <option key={group.id} value={group.id}>
                  {group.name}
                </option>
              ))}
            </select>
            {groups.length === 0 && !groupsLoading && (
              <p className="text-orange-500 mx-2 text-sm">Aucun groupe disponible. Veuillez d&apos;abord créer un groupe.</p>
            )}
          </div>
          <div>
            <label className={'mx-2'}>Date et heure de début</label>
            <input
              className="border-black/10 rounded-lg p-2 m-2 bg-gray-500 text-white dark:bg-white dark:text-black"
              type="datetime-local"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              required
            />
          </div>
          <div>
            <label className={'mx-2'}>Date et heure de fin <span className="text-red-500">*</span></label>
            <input
              className="border-black/10 rounded-lg p-2 m-2 bg-gray-500 text-white dark:bg-white dark:text-black"
              type="datetime-local"
              value={endTime}
              onChange={(e) => setEndTime(e.target.value)}
              required
            />
            {startTime && endTime && new Date(endTime) <= new Date(startTime) && (
              <p className="text-orange-500 mx-2 text-sm">La date de fin doit être après la date de début.</p>
            )}
          </div>
          <div>
            <label className={'mx-2'}>Modèles IA</label>
            {orgPreferencesLoading ? (
              <p className="text-gray-500 text-sm mx-2">Chargement des modèles disponibles...</p>
            ) : orgAllowedModels.length === 0 ? (
              <p className="text-gray-500 text-sm mx-2">Aucun modèle autorisé pour votre organisme</p>
            ) : (
              <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white m-2">
                {availableModels
                  .filter((model) => orgAllowedModels.includes(model.id))
                  .length === 0 ? (
                  <p className="text-gray-500 text-sm">Aucun modèle disponible</p>
                ) : (
                  availableModels
                    .filter((model) => orgAllowedModels.includes(model.id))
                    .map((model) => (
                      <div key={model.id} className="flex items-center">
                        <input
                          type="checkbox"
                          id={`model-create-${model.id}`}
                          checked={selectedModelsForCreate.includes(model.id)}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSelectedModelsForCreate([...selectedModelsForCreate, model.id]);
                            } else {
                              setSelectedModelsForCreate(
                                selectedModelsForCreate.filter((m) => m !== model.id)
                              );
                            }
                          }}
                          className="mr-2"
                        />
                        <label htmlFor={`model-create-${model.id}`} className="text-sm cursor-pointer">
                          {model.name}
                        </label>
                      </div>
                    ))
                )}
              </div>
            )}
          </div>
          <div className="flex justify-center w-full ">
              <Button className=" w-full bg-[#111827] dark:border shadow-accent-foreground mt-4" type="submit">Créer une Session</Button>
          </div>
        </form>
      </div>
    </Card>
  );
};

export default CreateSessionForm;
