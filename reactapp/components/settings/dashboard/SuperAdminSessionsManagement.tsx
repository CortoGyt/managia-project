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

interface Organization {
  _id: string;
  name?: string;
  nom?: string;
}

interface ModelOption {
  id: string;
  name: string;
  model_type?: string;
}

interface OrgPreference {
  organism_id: string;
  allowed_models: string[];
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

const SuperAdminSessionsManagement: React.FC = () => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string>('');
  const [formaturs, setFormaturs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isCreateSheetOpen, setIsCreateSheetOpen] = useState(false);
  const [editingSession, setEditingSession] = useState<Session | null>(null);
  const [isEditSheetOpen, setIsEditSheetOpen] = useState(false);
  const [availableModels, setAvailableModels] = useState<ModelOption[]>([]);
  const [selectedModelsForCreate, setSelectedModelsForCreate] = useState<string[]>([]);
  const [orgAllowedModels, setOrgAllowedModels] = useState<string[]>([]);
  const [orgPreferencesLoading, setOrgPreferencesLoading] = useState(false);

  const authFetch = useAuthFetch();
  const { user } = useUser();
  const { groups } = useGroups(selectedOrgId || undefined);

  const isSuperAdmin = user?.roles?.includes('SuperAdmin');

  // Récupère tous les modèles IA actifs (global, exécuté une seule fois)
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
        console.error('Échec du chargement des modèles IA :', err);
      }
    };

    fetchModels();
  }, [authFetch]);

  // État du formulaire de création
  const [createForm, setCreateForm] = useState({
    session_name: '',
    description: '',
    formateur_id: '',
    group_id: '',
    organization_id: '',
    start_time: '',
    end_time: '',
  });

  // État du formulaire d'édition
  const [editForm, setEditForm] = useState({
    description: '',
    start_time: '',
    end_time: '',
    status: '',
  });

  // Récupère les organismes
  useEffect(() => {
    if (!isSuperAdmin) return;

    const fetchOrgs = async () => {
      try {
        const result = await authFetch<Organization[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          const mappedOrgs = result.data.map((org: any) => ({
            ...org,
            name: org.nom || org.name || 'Sans nom'
          }));
          setOrganizations(mappedOrgs);
          if (mappedOrgs.length > 0 && !selectedOrgId) {
            setSelectedOrgId(mappedOrgs[0]._id);
          }
        }
      } catch (err) {
        console.error('Échec du chargement des organismes :', err);
      }
    };

    fetchOrgs();
  }, [isSuperAdmin, authFetch, selectedOrgId]);

  // Récupère les préférences de l'organisme et filtre les modèles quand selectedOrgId change
  useEffect(() => {
    if (!selectedOrgId) {
      setOrgAllowedModels([]);
      setSelectedModelsForCreate([]);
      return;
    }

    const fetchOrgPreferences = async () => {
      try {
        setOrgPreferencesLoading(true);
        const result = await authFetch<OrgPreference>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${selectedOrgId}/preferences`,
          { method: 'GET' }
        );
        if (result.success && result.data && result.data.allowed_models) {
          const allowedModels = result.data.allowed_models;
          setOrgAllowedModels(allowedModels);
          // Retire les modèles sélectionnés qui ne figurent plus dans la liste autorisée du nouvel organisme
          setSelectedModelsForCreate((prev) =>
            prev.filter((modelId) => allowedModels.includes(modelId))
          );
        } else {
          setOrgAllowedModels([]);
          setSelectedModelsForCreate([]);
        }
      } catch (err) {
        console.error("Échec du chargement des préférences de l'organisme :", err);
        setOrgAllowedModels([]);
        setSelectedModelsForCreate([]);
      } finally {
        setOrgPreferencesLoading(false);
      }
    };

    fetchOrgPreferences();
  }, [selectedOrgId, authFetch]);

  // Récupère les formateurs de l'organisme sélectionné.
  // AVANT : appel sans organism_id et sans selectedOrgId dans les dépendances → liste chargée
  // une seule fois au montage, jamais filtrée par organisme (le backend renvoyait alors tous
  // les formateurs de toutes les organisations au SuperAdmin).
  useEffect(() => {
    const fetchFormaturs = async () => {
      try {
        const params = new URLSearchParams({ organism_id: selectedOrgId });
        const result = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/formaturs?${params.toString()}`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          setFormaturs(result.data);
        } else {
          setFormaturs([]);
        }
      } catch (err) {
        console.error('Échec du chargement des formateurs :', err);
        setFormaturs([]);
      }
    };

    if (user && selectedOrgId) {
      fetchFormaturs();
    } else {
      setFormaturs([]);
    }
  }, [user, selectedOrgId, authFetch]);

  // Changement d'organisme : on vide le formateur et le groupe déjà choisis dans le formulaire
  // de création, sinon on pourrait créer une session rattachée au nouvel organisme mais avec
  // un formateur/groupe de l'ancien (le backend ne vérifie pas cette cohérence).
  useEffect(() => {
    setCreateForm((prev) => ({ ...prev, formateur_id: '', group_id: '' }));
  }, [selectedOrgId]);

  // Récupère les sessions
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
          // Filtre selon l'organisme sélectionné
          const filtered = selectedOrgId
            ? result.data.filter((s) => s.organization_id === selectedOrgId)
            : result.data;
          setSessions(filtered);
        } else {
          setError('Échec du chargement des sessions');
        }
      } catch (err) {
        setError('Échec du chargement des sessions');
      } finally {
        setLoading(false);
      }
    };

    if (selectedOrgId && isSuperAdmin) {
      fetchSessions();
    }
  }, [selectedOrgId, isSuperAdmin, authFetch]);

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
        organization_id: selectedOrgId,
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

      if (result.success && result.data) {
        alert('Session créée avec succès');
        setIsCreateSheetOpen(false);
        setCreateForm({
          session_name: '',
          description: '',
          formateur_id: '',
          group_id: '',
          organization_id: '',
          start_time: '',
          end_time: '',
        });
        setSelectedModelsForCreate([]);
        setError(null);
        // Recharge les sessions
        const refetch = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (refetch.success && refetch.data) {
          const filtered = refetch.data.filter((s) => s.organization_id === selectedOrgId);
          setSessions(filtered);
        }
      } else {
        setError(result.error || 'Échec de la création de la session');
      }
    } catch (err) {
      setError('Erreur lors de la création de la session');
    }
  };

  const handleEditOpen = (session: Session) => {
    setEditingSession(session);
    setEditForm({
      description: session.description || '',
      start_time: session.start_time,
      end_time: session.end_time,
      status: session.status || 'En cours',
    });
    setIsEditSheetOpen(true);
  };

  const handleEditSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!editingSession) return;

    if (!editForm.start_time || !editForm.end_time) {
      setError('Dates obligatoires');
      return;
    }

    const startDate = new Date(editForm.start_time);
    const endDate = new Date(editForm.end_time);
    if (endDate <= startDate) {
      setError('La date de fin doit être après la date de début');
      return;
    }

    try {
      const payload = {
        description: editForm.description,
        start_time: editForm.start_time ? localDatetimeInputToISOString(editForm.start_time) : undefined,
        end_time: editForm.end_time ? localDatetimeInputToISOString(editForm.end_time) : undefined,
        status: editForm.status,
      };

      const result = await authFetch<any>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/update/${editingSession._id}`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      );

      if (result.success && result.data) {
        alert('Session mise à jour');
        setIsEditSheetOpen(false);
        setEditingSession(null);
        setError(null);
        // Recharge les sessions
        const refetch = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (refetch.success && refetch.data) {
          const filtered = refetch.data.filter((s) => s.organization_id === selectedOrgId);
          setSessions(filtered);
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

      if (result.success && result.data) {
        alert('Session supprimée');
        // Recharge les sessions
        const refetch = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (refetch.success && refetch.data) {
          const filtered = refetch.data.filter((s) => s.organization_id === selectedOrgId);
          setSessions(filtered);
        }
      } else {
        setError(result.error || 'Échec de la suppression');
      }
    } catch (err) {
      setError('Erreur lors de la suppression');
    }
  };

  if (!isSuperAdmin) {
    return (
      <Card className="p-4 m-4 border text-black dark:bg-white shadow-md">
        <p className="text-red-600">Accès réservé aux SuperAdmin</p>
      </Card>
    );
  }

  return (
    <Card className="p-4 m-4 border font-semibold text-black dark:bg-white shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <h2 className="text-2xl mb-4 p-2 border-b-2 border-black">Gestion des Sessions</h2>

      {error && <p className="text-red-600 mb-4">{error}</p>}

      {organizations.length > 0 && (
        <div className="mb-4 flex items-center gap-2">
          <label htmlFor="org-select" className="font-semibold">Organisme:</label>
          <select
            id="org-select"
            value={selectedOrgId}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="border border-gray-300 rounded px-3 py-2 bg-white text-black"
          >
            {organizations.map((org) => (
              <option key={org._id} value={org._id}>
                {org.name}
              </option>
            ))}
          </select>
        </div>
      )}

      <Sheet open={isCreateSheetOpen} onOpenChange={setIsCreateSheetOpen}>
        <SheetTrigger asChild>
          <Button className="mb-4 bg-green-600 text-white hover:bg-green-700">
            + Créer une Session
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-full sm:w-[600px] overflow-y-auto">
          <SheetHeader>
            <SheetTitle>Créer une nouvelle Session</SheetTitle>
          </SheetHeader>
          <form onSubmit={handleCreateSubmit} className="space-y-4 mt-6">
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
              <label className="block font-semibold mb-2">Description</label>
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
                <option value="">Sélectionnez un formateur</option>
                {formaturs.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.prenom && f.nom ? `${f.prenom} ${f.nom}${f.matricule ? ` (${f.matricule})` : ''}` : f.email}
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
                <option value="">Sélectionnez un groupe</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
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
              {orgPreferencesLoading ? (
                <p className="text-gray-500 text-sm">Chargement des modèles IA disponibles...</p>
              ) : orgAllowedModels.length === 0 ? (
                <p className="text-gray-500 text-sm">Aucun modèle IA autorisé pour cet organisme</p>
              ) : (
                <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white">
                  {availableModels
                    .filter((model) => orgAllowedModels.includes(model.id))
                    .length === 0 ? (
                    <p className="text-gray-500 text-sm">Aucun modèle IA disponible</p>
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

            <p className="text-sm text-gray-600 p-2 border-l-2 border-blue-500">
              Note : L&apos;allocation des modèles IA est définie au moment de la création et ne peut pas être modifiée ultérieurement.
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
        <p className="text-gray-600">Aucune session trouvée pour cet organisme.</p>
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
                <Button
                  onClick={() => handleEditOpen(session)}
                  className="bg-blue-500 text-white hover:bg-blue-600"
                >
                  Modifier
                </Button>
                <Button
                  onClick={() => handleDelete(session._id)}
                  className="bg-red-500 text-white hover:bg-red-600"
                >
                  Supprimer
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      <Sheet open={isEditSheetOpen} onOpenChange={setIsEditSheetOpen}>
        <SheetContent side="left" className="w-full sm:w-[600px] overflow-y-auto">
          <SheetHeader>
            <SheetTitle>Modifier la Session: {editingSession?.session_name}</SheetTitle>
          </SheetHeader>
          <form onSubmit={handleEditSubmit} className="space-y-4 mt-6">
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
              <label className="block font-semibold mb-2">Date et heure de début *</label>
              <input
                type="datetime-local"
                value={editForm.start_time}
                onChange={(e) => setEditForm({ ...editForm, start_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label className="block font-semibold mb-2">Date et heure de fin *</label>
              <input
                type="datetime-local"
                value={editForm.end_time}
                onChange={(e) => setEditForm({ ...editForm, end_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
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

            <p className="text-sm text-gray-600 p-2 border-l-2 border-gray-400">
              Note : Les champs nom de la session, groupe, formateur et organisme ne peuvent pas être modifiés.
            </p>

            <Button type="submit" className="w-full bg-blue-600 text-white hover:bg-blue-700">
              Mettre à jour la Session
            </Button>
          </form>
        </SheetContent>
      </Sheet>
    </Card>
  );
};

export default SuperAdminSessionsManagement;
