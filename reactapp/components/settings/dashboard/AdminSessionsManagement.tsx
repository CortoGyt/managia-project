"use client";

import React, { useState, useEffect } from 'react';
import { Session } from '@/types';
import { Card } from '@/components/ui/Card';
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useGroups } from "@/hooks/useGroups";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { localDatetimeInputToISOString, isSessionActuallyOver } from "@/lib/utils";

interface ModelOption {
  id: string;
  name: string;
  model_type?: string;
}

const formatDateTime = (dateTimeString: string | number | Date) => {
  const options = {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  };
  const date = new Date(dateTimeString);
  return date.toLocaleString('fr-FR');
};

const AdminSessionsManagement: React.FC = () => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [formaturs, setFormaturs] = useState<any[]>([]);
  const [availableModels, setAvailableModels] = useState<ModelOption[]>([]);
  const [orgAllowedModels, setOrgAllowedModels] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isCreateSheetOpen, setIsCreateSheetOpen] = useState(false);
  const [editingSession, setEditingSession] = useState<Session | null>(null);
  const [isEditSheetOpen, setIsEditSheetOpen] = useState(false);
  const [selectedModelsForCreate, setSelectedModelsForCreate] = useState<string[]>([]);

  const authFetch = useAuthFetch();
  const { user } = useUser();
  const { groups } = useGroups(user?.organism_id);

  const isAdmin = user?.roles?.includes('Admin') && !user?.roles?.includes('SuperAdmin');

  // Form state for create
  const [createForm, setCreateForm] = useState({
    session_name: '',
    description: '',
    formateur_id: '',
    group_id: '',
    start_time: '',
    end_time: '',
    model_allocation: [] as string[],
  });

  // Form state for edit
  const [editForm, setEditForm] = useState({
    description: '',
    start_time: '',
    end_time: '',
    status: '',
  });

  // Fetch formaturs
  useEffect(() => {
    const fetchFormaturs = async () => {
      try {
        const result = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/formaturs`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          setFormaturs(result.data);
        }
      } catch (err) {
        console.error('Failed to fetch formaturs:', err);
      }
    };

    if (user) {
      fetchFormaturs();
    }
  }, [user, authFetch]);

  // Fetch available models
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
            name: m.display_name || m.model_name || m.name
          }));
          setAvailableModels(models);
        }
      } catch (err) {
        console.error('Failed to fetch models:', err);
      }
    };

    fetchModels();
  }, [authFetch]);

  // Fetch organization allowed models
  useEffect(() => {
    if (!user?.organism_id) {
      setOrgAllowedModels([]);
      return;
    }
    const fetchOrgPreferences = async () => {
      try {
        const result = await authFetch<{ allowed_models: string[] }>(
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
      }
    };
    fetchOrgPreferences();
  }, [user?.organism_id, authFetch]);

  // Clean up selected models when allowed models change
  useEffect(() => {
    setSelectedModelsForCreate((prev) =>
      prev.filter((modelId) => orgAllowedModels.includes(modelId))
    );
  }, [orgAllowedModels]);

  // Fetch sessions for Admin's organization
  useEffect(() => {
    const fetchSessions = async () => {
      try {
        setLoading(true);
        setError(null);
        const result = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          // Admin automatically sees only their org's sessions (backend enforces this)
          setSessions(result.data);
        } else {
          setError('Failed to fetch sessions');
        }
      } catch (err) {
        setError('Failed to fetch sessions');
      } finally {
        setLoading(false);
      }
    };

    if (isAdmin) {
      fetchSessions();
    }
  }, [isAdmin, authFetch]);

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!createForm.session_name || !createForm.formateur_id || !createForm.group_id ||
        !createForm.start_time || !createForm.end_time) {
      setError('Veuillez remplir tous les champs obligatoires');
      return;
    }

    const startDate = new Date(createForm.start_time);
    const endDate = new Date(createForm.end_time);
    if (endDate <= startDate) {
      setError('La date de fin doit être après la date de début');
      return;
    }

    try {
      const payload = {
        session_name: createForm.session_name,
        description: createForm.description || undefined,
        formateur_id: createForm.formateur_id,
        start_time: localDatetimeInputToISOString(createForm.start_time),
        end_time: localDatetimeInputToISOString(createForm.end_time),
        group_id: createForm.group_id,
        organization_id: user?.organism_id,
        model_allocation: selectedModelsForCreate,
      };

      const result = await authFetch<any>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/create_session`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      );

      if (result.success) {
        alert('Session créée avec succès');
        setIsCreateSheetOpen(false);
        setCreateForm({
          session_name: '',
          description: '',
          formateur_id: '',
          group_id: '',
          start_time: '',
          end_time: '',
          model_allocation: [],
        });
        setSelectedModelsForCreate([]);
        setError(null);
        // Refetch sessions
        const refetch = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (refetch.success && refetch.data) {
          setSessions(refetch.data);
        }
      } else {
        setError(result.error || 'Échec de la création');
      }
    } catch (err) {
      setError('Erreur lors de la création');
    }
  };

  const handleEditSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!editingSession) return;

    const startDate = new Date(editForm.start_time || editingSession.start_time);
    const endDate = new Date(editForm.end_time || editingSession.end_time);
    if (endDate <= startDate) {
      setError('La date de fin doit être après la date de début');
      return;
    }

    try {
      const payload = {
        description: editForm.description !== '' ? editForm.description : undefined,
        start_time: editForm.start_time ? localDatetimeInputToISOString(editForm.start_time) : undefined,
        end_time: editForm.end_time ? localDatetimeInputToISOString(editForm.end_time) : undefined,
        status: editForm.status || undefined,
      };

      const result = await authFetch<any>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/update/${editingSession._id}`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      );

      if (result.success) {
        alert('Session mise à jour avec succès');
        setIsEditSheetOpen(false);
        setEditingSession(null);
        setEditForm({ description: '', start_time: '', end_time: '', status: '' });
        setError(null);
        // Refetch sessions
        const refetch = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (refetch.success && refetch.data) {
          setSessions(refetch.data);
        }
      } else {
        setError(result.error || 'Échec de la mise à jour');
      }
    } catch (err) {
      setError('Erreur lors de la mise à jour');
    }
  };

  const handleDelete = async (sessionId: string) => {
    if (!confirm('Êtes-vous sûr de vouloir supprimer cette session ? Cette action est irréversible.')) {
      return;
    }

    try {
      const result = await authFetch<any>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/delete/${sessionId}`,
        { method: 'DELETE' }
      );

      if (result.success) {
        alert('Session supprimée');
        // Refetch sessions
        const refetch = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (refetch.success && refetch.data) {
          setSessions(refetch.data);
        }
      } else {
        setError(result.error || 'Échec de la suppression');
      }
    } catch (err) {
      setError('Erreur lors de la suppression');
    }
  };

  if (!isAdmin) {
    return (
      <Card className="p-4 m-4 border text-black dark:bg-white shadow-md">
        <p className="text-red-600">Accès réservé aux Administrateurs</p>
      </Card>
    );
  }

  return (
    <Card className="p-4 m-4 border font-semibold text-black dark:bg-white shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <h2 className="text-2xl mb-4 p-2 border-b-2 border-black">Gestion des Sessions (Votre Organisation)</h2>

      {error && <p className="text-red-600 mb-4">{error}</p>}

      <Sheet open={isCreateSheetOpen} onOpenChange={setIsCreateSheetOpen}>
        <SheetTrigger asChild>
          <Button className="mb-4 bg-green-600 text-white hover:bg-green-700">
            + Créer une Session
          </Button>
        </SheetTrigger>
        <SheetContent className="max-w-2xl overflow-y-auto max-h-screen">
          <SheetHeader>
            <SheetTitle>Créer une Nouvelle Session</SheetTitle>
          </SheetHeader>
          <form onSubmit={handleCreateSubmit} className="space-y-4 mt-4">
            <div>
              <label className="block font-semibold mb-2">Nom de la Session *</label>
              <input
                type="text"
                value={createForm.session_name}
                onChange={(e) => setCreateForm({ ...createForm, session_name: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label className="block font-semibold mb-2">Description (optionnel)</label>
              <textarea
                value={createForm.description}
                onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                rows={3}
              />
            </div>

            <div>
              <label className="block font-semibold mb-2">Formateur *</label>
              <select
                value={createForm.formateur_id}
                onChange={(e) => setCreateForm({ ...createForm, formateur_id: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              >
                <option value="">Sélectionner un formateur</option>
                {formaturs.map((fmt) => (
                  <option key={fmt.id} value={fmt.id}>
                    {fmt.prenom} {fmt.nom}{fmt.matricule ? ` (${fmt.matricule})` : ''}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-semibold mb-2">Groupe *</label>
              <select
                value={createForm.group_id}
                onChange={(e) => setCreateForm({ ...createForm, group_id: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              >
                <option value="">Sélectionner un groupe</option>
                {groups.map((group) => (
                  <option key={group.id} value={group.id}>
                    {group.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-semibold mb-2">Date et heure de début *</label>
              <input
                type="datetime-local"
                value={createForm.start_time}
                onChange={(e) => setCreateForm({ ...createForm, start_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label className="block font-semibold mb-2">Date et heure de fin *</label>
              <input
                type="datetime-local"
                value={createForm.end_time}
                onChange={(e) => setCreateForm({ ...createForm, end_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label className="block font-semibold mb-2">Modèles IA</label>
              <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white">
                {availableModels.filter((model) => orgAllowedModels.includes(model.id)).length === 0 ? (
                  <p className="text-gray-500 text-sm">Aucun modèle autorisé pour votre organisme</p>
                ) : (
                  availableModels.filter((model) => orgAllowedModels.includes(model.id)).map((model) => (
                    <div key={model.id} className="flex items-center">
                      <input
                        type="checkbox"
                        id={`model-create-${model.id}`}
                        checked={selectedModelsForCreate.includes(model.id)}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setSelectedModelsForCreate([...selectedModelsForCreate, model.id]);
                          } else {
                            setSelectedModelsForCreate(selectedModelsForCreate.filter((m) => m !== model.id));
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
            </div>

            <p className="text-sm text-gray-600 p-2 border-l-2 border-blue-500">
              Note: L&apos;allocation des modèles est définie au moment de la création et ne peut pas être modifiée ultérieurement.
            </p>

            <Button type="submit" className="w-full bg-blue-600 text-white hover:bg-blue-700">
              Créer la Session
            </Button>
          </form>
        </SheetContent>
      </Sheet>

      {loading ? (
        <p>Chargement des sessions...</p>
      ) : sessions.length === 0 ? (
        <p className="text-gray-600">Aucune session trouvée.</p>
      ) : (
        <div className="space-y-4">
          {sessions.map((session) => (
            <div key={session._id} className="border rounded p-4 bg-gray-50 dark:bg-gray-100">
              <div className="flex justify-between items-start mb-2">
                <div>
                  <h3 className="font-bold text-lg">{session.session_name}</h3>
                  <p className="text-sm text-gray-600">{session.description}</p>
                </div>
                <span className={`px-3 py-1 rounded text-white text-sm font-semibold ${
                  isSessionActuallyOver(session) ? 'bg-gray-500' : 'bg-green-500'
                }`}>
                  {isSessionActuallyOver(session) ? 'Terminé' : 'En cours'}
                </span>
              </div>

              <p className="text-sm mb-2">
                <strong>Formateur:</strong> {session.formateur_name}
              </p>
              <p className="text-sm mb-2">
                <strong>Début:</strong> {formatDateTime(session.start_time)}
              </p>
              <p className="text-sm mb-2">
                <strong>Fin:</strong> {formatDateTime(session.end_time)}
              </p>

              <div className="flex gap-2 mt-4">
                <Sheet open={isEditSheetOpen && editingSession?._id === session._id} onOpenChange={setIsEditSheetOpen}>
                  <SheetTrigger asChild>
                    <Button
                      className="bg-blue-600 text-white hover:bg-blue-700"
                      onClick={() => {
                        setEditingSession(session);
                        setEditForm({
                          description: session.description || '',
                          start_time: session.start_time || '',
                          end_time: session.end_time || '',
                          status: session.status || '',
                        });
                      }}
                    >
                      Modifier
                    </Button>
                  </SheetTrigger>
                  <SheetContent className="max-w-2xl overflow-y-auto max-h-screen">
                    <SheetHeader>
                      <SheetTitle>Modifier la Session</SheetTitle>
                    </SheetHeader>
                    <form onSubmit={handleEditSubmit} className="space-y-4 mt-4">
                      <div>
                        <label className="block font-semibold mb-2">Description</label>
                        <textarea
                          value={editForm.description}
                          onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                          rows={3}
                        />
                      </div>

                      <div>
                        <label className="block font-semibold mb-2">Date et heure de début</label>
                        <input
                          type="datetime-local"
                          value={editForm.start_time}
                          onChange={(e) => setEditForm({ ...editForm, start_time: e.target.value })}
                          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                        />
                      </div>

                      <div>
                        <label className="block font-semibold mb-2">Date et heure de fin</label>
                        <input
                          type="datetime-local"
                          value={editForm.end_time}
                          onChange={(e) => setEditForm({ ...editForm, end_time: e.target.value })}
                          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                        />
                      </div>

                      <div>
                        <label className="block font-semibold mb-2">Statut</label>
                        <select
                          value={editForm.status}
                          onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                        >
                          <option value="En cours">En cours</option>
                          <option value="Terminé">Terminé</option>
                        </select>
                      </div>

                      <p className="text-sm text-gray-600 p-2 border-l-2 border-yellow-500">
                        Les champs nom de la session, groupe, formateur, et organisation ne peuvent pas être modifiés.
                      </p>

                      <Button type="submit" className="w-full bg-blue-600 text-white hover:bg-blue-700">
                        Mettre à jour
                      </Button>
                    </form>
                  </SheetContent>
                </Sheet>

                <Button
                  className="bg-red-600 text-white hover:bg-red-700"
                  onClick={() => handleDelete(session._id)}
                >
                  Supprimer
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};

export default AdminSessionsManagement;
