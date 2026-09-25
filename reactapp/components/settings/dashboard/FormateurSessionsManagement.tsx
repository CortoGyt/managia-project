"use client";

import React, { useState, useEffect } from 'react';
import { SessionTemplate, Session } from '@/types';
import { Card } from '@/components/ui/Card';
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useGroups } from '@/hooks/useGroups';
import { useUser } from "@/components/user/UserContext";
import { CloneSessionTemplateRequest, sessionTemplateService } from "@/services/sessionTemplateService";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { isoStringToLocalDatetimeInputValue, isSessionActuallyOver } from "@/lib/utils";

interface GroupOption {
  id: string;
  name: string;
}

const FormateurSessionsManagement: React.FC = () => {
  const [templates, setTemplates] = useState<SessionTemplate[]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loadingTemplates, setLoadingTemplates] = useState(true);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cloningTemplate, setCloningTemplate] = useState<SessionTemplate | null>(null);
  const [editingSession, setEditingSession] = useState<Session | null>(null);
  const [isEditSheetOpen, setIsEditSheetOpen] = useState(false);
  const authFetch = useAuthFetch();
  const { user } = useUser();
  const { groups } = useGroups(user?.organism_id);

  const isFormateur = user?.roles?.includes('Formateur') && !user?.roles?.includes('Admin') && !user?.roles?.includes('SuperAdmin');

  // Récupère les templates disponibles pour le Formateur
  useEffect(() => {
    if (!isFormateur) return;

    const fetchTemplates = async () => {
      try {
        setLoadingTemplates(true);
        const result = await authFetch<SessionTemplate[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/templates/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          setTemplates(result.data);
        } else {
          setTemplates([]);
        }
      } catch (err) {
        console.error('Échec du chargement des templates :', err);
        setTemplates([]);
      } finally {
        setLoadingTemplates(false);
      }
    };

    fetchTemplates();
  }, [isFormateur, authFetch]);

  // Récupère les sessions du Formateur
  useEffect(() => {
    if (!isFormateur) return;

    const fetchSessions = async () => {
      try {
        setLoadingSessions(true);
        const result = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          setSessions(result.data);
        } else {
          setSessions([]);
        }
      } catch (err) {
        console.error('Échec du chargement des sessions :', err);
        setSessions([]);
      } finally {
        setLoadingSessions(false);
      }
    };

    fetchSessions();
  }, [isFormateur, authFetch]);

  const handleCloneTemplate = async (
    templateId: string,
    cloneData: CloneSessionTemplateRequest
  ) => {
    try {
      await sessionTemplateService.cloneTemplate(templateId, cloneData);
      setCloningTemplate(null);
      alert('Session créée depuis le template avec succès');
      // Rafraîchit la liste des sessions
      const result = await authFetch<Session[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
        { method: 'GET' }
      );
      if (result.success && result.data) {
        setSessions(result.data);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erreur lors du clonage du template';
      alert(`Erreur: ${msg}`);
    }
  };

  const handleEditSession = async (sessionId: string, updatedData: any) => {
    try {
      await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/update/${sessionId}`,
        {
          method: 'PUT',
          body: JSON.stringify(updatedData),
        }
      );
      setEditingSession(null);
      setIsEditSheetOpen(false);
      alert('Session mise à jour avec succès');
      // Rafraîchit les sessions
      const result = await authFetch<Session[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
        { method: 'GET' }
      );
      if (result.success && result.data) {
        setSessions(result.data);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erreur lors de la mise à jour';
      alert(`Erreur: ${msg}`);
    }
  };

  const handleDeleteSession = async (sessionId: string) => {
    if (!confirm('Êtes-vous sûr de vouloir supprimer cette session ? Cette action est irréversible.')) {
      return;
    }

    try {
      await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/delete/${sessionId}`,
        { method: 'DELETE' }
      );
      alert('Session supprimée avec succès');
      // Rafraîchit les sessions
      const result = await authFetch<Session[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
        { method: 'GET' }
      );
      if (result.success && result.data) {
        setSessions(result.data);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Erreur lors de la suppression';
      alert(`Erreur: ${msg}`);
    }
  };

  if (!isFormateur) {
    return (
      <Card className="p-4 m-4 border text-black dark:bg-white shadow-md">
        <p className="text-red-600">Accès réservé aux Formateurs</p>
      </Card>
    );
  }

  if (loadingTemplates || loadingSessions) {
    return <p className="p-4">Chargement...</p>;
  }

  return (
    <Card className="p-4 m-4 border font-semibold text-black dark:bg-white shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <h2 className="text-2xl mb-4 p-2 border-b-2 border-black">Gestion des Sessions (Formateur)</h2>

      {error && <p className="text-red-600 mb-4">{error}</p>}

      {/* Section des templates */}
      <div className="mb-8">
        <h3 className="text-xl font-semibold mb-4">Créer une Session à partir d&apos;un Template</h3>
        {templates.length === 0 ? (
          <p className="text-gray-600">Aucun template disponible</p>
        ) : (
          <div className="space-y-2 max-h-96 overflow-y-auto border rounded p-4">
            {templates.map((template) => (
              <div key={template._id} className="flex justify-between items-center p-3 border rounded bg-gray-50 dark:bg-gray-100">
                <div className="flex-1">
                  <p className="font-semibold">{template.name}</p>
                  <p className="text-sm text-gray-600">{template.description}</p>
                </div>
                <Sheet open={cloningTemplate?._id === template._id} onOpenChange={(open) => {
                  if (!open) setCloningTemplate(null);
                }}>
                  <SheetTrigger asChild>
                    <Button
                      className="bg-blue-600 text-white hover:bg-blue-700 ml-2"
                      onClick={() => setCloningTemplate(template)}
                    >
                      Cloner
                    </Button>
                  </SheetTrigger>
                  <SheetContent className="max-w-2xl overflow-y-auto max-h-screen">
                    <SheetHeader>
                      <SheetTitle>Cloner le Template: {cloningTemplate?.name}</SheetTitle>
                    </SheetHeader>
                    {cloningTemplate && (
                      <CloneFormateurTemplateForm
                        template={cloningTemplate}
                        userOrganismId={user?.organism_id}
                        groups={groups}
                        currentFormateurId={user?.id}
                        onSubmit={(cloneData) =>
                          handleCloneTemplate(cloningTemplate._id, cloneData)
                        }
                        onClose={() => setCloningTemplate(null)}
                      />
                    )}
                  </SheetContent>
                </Sheet>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Section des sessions */}
      <div>
        <h3 className="text-xl font-semibold mb-4">Mes Sessions</h3>
        {sessions.length === 0 ? (
          <p className="text-gray-600">Aucune session</p>
        ) : (
          <div className="space-y-3 max-h-96 overflow-y-auto border rounded p-4">
            {sessions.map((session) => (
              <div key={session._id} className="p-4 border rounded bg-gray-50 dark:bg-gray-100">
                <div className="flex justify-between items-start mb-2">
                  <div className="flex-1">
                    <p className="font-semibold text-lg">{session.session_name}</p>
                    <p className="text-sm text-gray-600">{session.description}</p>
                    <p className="text-xs text-gray-500 mt-1">
                      {new Date(session.start_time).toLocaleString()} - {new Date(session.end_time).toLocaleString()}
                    </p>
                    <span className={`px-3 py-1 rounded text-white text-sm font-semibold mt-2 inline-block ${
                      isSessionActuallyOver(session) ? 'bg-gray-500' : 'bg-green-500'
                    }`}>
                      {isSessionActuallyOver(session) ? 'Terminé' : 'En cours'}
                    </span>
                  </div>
                  <div className="flex gap-2 ml-4">
                    <Sheet open={isEditSheetOpen && editingSession?._id === session._id} onOpenChange={setIsEditSheetOpen}>
                      <SheetTrigger asChild>
                        <Button
                          className="bg-yellow-500 text-white hover:bg-yellow-600"
                          onClick={() => {
                            setEditingSession(session);
                            setIsEditSheetOpen(true);
                          }}
                        >
                          Éditer
                        </Button>
                      </SheetTrigger>
                      <SheetContent className="max-w-2xl overflow-y-auto max-h-screen">
                        <SheetHeader>
                          <SheetTitle>Éditer la Session</SheetTitle>
                        </SheetHeader>
                        {editingSession && (
                          <EditSessionForm
                            session={editingSession}
                            onSubmit={(updatedData) =>
                              handleEditSession(editingSession._id, updatedData)
                            }
                            onClose={() => {
                              setEditingSession(null);
                              setIsEditSheetOpen(false);
                            }}
                          />
                        )}
                      </SheetContent>
                    </Sheet>
                    <Button
                      className="bg-red-600 text-white hover:bg-red-700"
                      onClick={() => handleDeleteSession(session._id)}
                    >
                      Supprimer
                    </Button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  );
};

interface CloneFormateurTemplateFormProps {
  template: SessionTemplate;
  userOrganismId?: string;
  groups: any[];
  currentFormateurId?: string;
  onSubmit: (data: CloneSessionTemplateRequest) => Promise<void>;
  onClose: () => void;
}

const CloneFormateurTemplateForm: React.FC<CloneFormateurTemplateFormProps> = ({
  template,
  userOrganismId,
  groups,
  currentFormateurId,
  onSubmit,
  onClose,
}) => {
  const [selectedGroupId, setSelectedGroupId] = useState('');
  const [startTime, setStartTime] = useState('');
  const [sessionName, setSessionName] = useState(template.name || '');
  const [description, setDescription] = useState(template.description || '');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validate = () => {
    const newErrors: Record<string, string> = {};

    if (!selectedGroupId) newErrors.group = 'Le groupe est requis';
    if (!startTime) newErrors.startTime = 'La date de début est requise';

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    const startDate = new Date(startTime);
    if (Number.isNaN(startDate.getTime())) {
      setErrors({ startTime: 'Date de début invalide' });
      return;
    }

    try {
      setIsSubmitting(true);
      await onSubmit({
        group_id: selectedGroupId,
        formateur_id: currentFormateurId || '',
        start_time: startDate.toISOString(),
        session_name: sessionName.trim() || undefined,
        description: description.trim() || undefined,
      });
    } catch (err) {
      console.error("Erreur lors de l'envoi :", err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4 mt-4">
      <div>
        <label className="block font-semibold mb-2">Nom de la Session</label>
        <input
          type="text"
          value={sessionName}
          onChange={(e) => setSessionName(e.target.value)}
          placeholder="Reprendre le nom du template ou personnaliser"
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        />
      </div>

      <div>
        <label className="block font-semibold mb-2">Description</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Description optionnelle"
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          rows={3}
        />
      </div>

      <div>
        <label className="block font-semibold mb-2">Groupe *</label>
        {errors.group && <p className="text-red-600 text-sm mb-1">{errors.group}</p>}
        <select
          value={selectedGroupId}
          onChange={(e) => setSelectedGroupId(e.target.value)}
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
        <label className="block font-semibold mb-2">Date/Heure de Début *</label>
        {errors.startTime && <p className="text-red-600 text-sm mb-1">{errors.startTime}</p>}
        <input
          type="datetime-local"
          value={startTime}
          onChange={(e) => setStartTime(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          required
        />
      </div>

      <div className="flex gap-2 pt-4">
        <button
          type="submit"
          disabled={isSubmitting}
          className="flex-1 bg-green-600 text-white font-semibold py-2 rounded hover:bg-green-700 disabled:opacity-50"
        >
          {isSubmitting ? 'Clonage...' : 'Cloner la Session'}
        </button>
        <button
          type="button"
          onClick={onClose}
          className="flex-1 bg-gray-400 text-white font-semibold py-2 rounded hover:bg-gray-500"
        >
          Annuler
        </button>
      </div>
    </form>
  );
};

interface EditSessionFormProps {
  session: Session;
  onSubmit: (data: any) => Promise<void>;
  onClose: () => void;
}

const EditSessionForm: React.FC<EditSessionFormProps> = ({
  session,
  onSubmit,
  onClose,
}) => {
  const [description, setDescription] = useState(session.description || '');
  const [startTime, setStartTime] = useState(
    isoStringToLocalDatetimeInputValue(session.start_time)
  );
  const [endTime, setEndTime] = useState(
    isoStringToLocalDatetimeInputValue(session.end_time)
  );
  const [status, setStatus] = useState(session.status || 'À venir');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validate = () => {
    const newErrors: Record<string, string> = {};

    const startDate = new Date(startTime);
    const endDate = new Date(endTime);

    if (Number.isNaN(startDate.getTime())) {
      newErrors.startTime = 'Date de début invalide';
    }
    if (Number.isNaN(endDate.getTime())) {
      newErrors.endTime = 'Date de fin invalide';
    }
    if (startDate >= endDate) {
      newErrors.endTime = 'La date de fin doit être après la date de début';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    try {
      setIsSubmitting(true);
      await onSubmit({
        description: description.trim() || undefined,
        start_time: new Date(startTime).toISOString(),
        end_time: new Date(endTime).toISOString(),
        status,
      });
    } catch (err) {
      console.error("Erreur lors de l'envoi :", err);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4 mt-4">
      <div>
        <label className="block font-semibold mb-2">Description</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          rows={3}
        />
      </div>

      <div>
        <label className="block font-semibold mb-2">Date/Heure de Début</label>
        {errors.startTime && <p className="text-red-600 text-sm mb-1">{errors.startTime}</p>}
        <input
          type="datetime-local"
          value={startTime}
          onChange={(e) => setStartTime(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        />
      </div>

      <div>
        <label className="block font-semibold mb-2">Date/Heure de Fin</label>
        {errors.endTime && <p className="text-red-600 text-sm mb-1">{errors.endTime}</p>}
        <input
          type="datetime-local"
          value={endTime}
          onChange={(e) => setEndTime(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        />
      </div>

      <div>
        <label className="block font-semibold mb-2">Status</label>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        >
          <option value="À venir">À venir</option>
          <option value="En cours">En cours</option>
          <option value="Terminée">Terminée</option>
          <option value="Annulée">Annulée</option>
        </select>
      </div>

      <div className="flex gap-2 pt-4">
        <button
          type="submit"
          disabled={isSubmitting}
          className="flex-1 bg-blue-600 text-white font-semibold py-2 rounded hover:bg-blue-700 disabled:opacity-50"
        >
          {isSubmitting ? 'Mise à jour...' : 'Enregistrer'}
        </button>
        <button
          type="button"
          onClick={onClose}
          className="flex-1 bg-gray-400 text-white font-semibold py-2 rounded hover:bg-gray-500"
        >
          Annuler
        </button>
      </div>
    </form>
  );
};

export default FormateurSessionsManagement;
