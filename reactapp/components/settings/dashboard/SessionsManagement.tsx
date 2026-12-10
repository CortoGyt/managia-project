"use client";

import React, { useState, useEffect, useCallback } from 'react';
import { FormateurApi, ModeleActif, OrganismeApi } from "@/lib/types-api";
import { Session } from '@/types';
import { Card } from '@/components/ui/Card';
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useOrgPreferences } from "@/hooks/useOrgPreferences";
import { useUser } from "@/components/user/UserContext";
import { useGroups } from "@/hooks/useGroups";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import {
  formaterDateHeure,
  chaineIsoVersValeurDatetimeLocale,
  estSessionReellementTerminee,
  valeurDatetimeLocaleVersChaineIso,
} from "@/lib/utils";

interface Organization {
  _id: string;
  name: string;
}

interface ModelOption {
  id: string;
  name: string;
}

const FORMULAIRE_CREATION_VIDE = {
  session_name: '',
  description: '',
  formateur_id: '',
  group_id: '',
  start_time: '',
  end_time: '',
};

/**
 * Gestion des sessions (création, modification, suppression) pour le SuperAdmin et l'Admin.
 *
 * L'Admin gère l'organisme auquel il appartient ; le SuperAdmin choisit l'organisme dans un sélecteur.
 * Tout le reste est identique : `orgId` est l'organisme dont on gère les sessions.
 */
const SessionsManagement: React.FC = () => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string>('');
  const [formaturs, setFormaturs] = useState<FormateurApi[]>([]);
  const [availableModels, setAvailableModels] = useState<ModelOption[]>([]);
  const [selectedModelsForCreate, setSelectedModelsForCreate] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isCreateSheetOpen, setIsCreateSheetOpen] = useState(false);
  const [editingSession, setEditingSession] = useState<Session | null>(null);
  const [isEditSheetOpen, setIsEditSheetOpen] = useState(false);
  const [createForm, setCreateForm] = useState(FORMULAIRE_CREATION_VIDE);
  const [editForm, setEditForm] = useState({
    description: '',
    start_time: '',
    end_time: '',
    status: '',
  });

  const authFetch = useAuthFetch();
  const { user } = useUser();

  const isSuperAdmin = !!user?.roles?.includes('SuperAdmin');
  const isAdmin = !!user?.roles?.includes('Admin');
  const orgId: string | undefined = (isSuperAdmin ? selectedOrgId : user?.organism_id) || undefined;

  const { groups } = useGroups(orgId);
  const { allowedModels: orgAllowedModels, isLoading: orgPreferencesLoading } = useOrgPreferences(orgId);
  const modelesAutorises = availableModels.filter((model) => orgAllowedModels.includes(model.id));

  // Récupère tous les modèles IA actifs (global, exécuté une seule fois)
  useEffect(() => {
    const recupererModeles = async () => {
      try {
        const result = await authFetch<ModeleActif[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          const models = result.data.map((m) => ({
            id: m.model_id,
            name: m.display_name || m.name || '',
          }));
          setAvailableModels(models);
        }
      } catch (err) {
        console.error('Échec du chargement des modèles IA :', err);
      }
    };

    recupererModeles();
  }, [authFetch]);

  // Récupère les organismes (le sélecteur est réservé au SuperAdmin)
  useEffect(() => {
    if (!isSuperAdmin) return;

    const recupererOrganismes = async () => {
      try {
        const result = await authFetch<OrganismeApi[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          const orgs = result.data.map((org) => ({
            _id: org._id,
            name: org.nom || org.name || 'Sans nom',
          }));
          setOrganizations(orgs);
          if (orgs.length > 0) {
            setSelectedOrgId((prev) => prev || orgs[0]._id);
          }
        }
      } catch (err) {
        console.error('Échec du chargement des organismes :', err);
      }
    };

    recupererOrganismes();
  }, [isSuperAdmin, authFetch]);

  // Retire les modèles sélectionnés qui ne sont plus autorisés pour l'organisme
  useEffect(() => {
    setSelectedModelsForCreate((prev) =>
      prev.filter((modelId) => orgAllowedModels.includes(modelId))
    );
  }, [orgAllowedModels]);

  // Récupère les formateurs de l'organisme (un Admin ne peut de toute façon obtenir que les siens)
  useEffect(() => {
    if (!orgId) {
      setFormaturs([]);
      return;
    }

    const recupererFormateurs = async () => {
      try {
        const params = new URLSearchParams({ organism_id: orgId });
        const result = await authFetch<FormateurApi[]>(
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

    recupererFormateurs();
  }, [orgId, authFetch]);

  // Changement d'organisme : on vide le formateur et le groupe déjà choisis dans le formulaire
  // de création, sinon on pourrait créer une session rattachée au nouvel organisme mais avec
  // un formateur/groupe de l'ancien (le backend ne vérifie pas cette cohérence).
  useEffect(() => {
    setCreateForm((prev) => ({ ...prev, formateur_id: '', group_id: '' }));
  }, [orgId]);

  // Charge les sessions de l'organisme ; renvoie false si la réponse n'est pas valide
  const chargerSessions = useCallback(async (): Promise<boolean> => {
    const result = await authFetch<Session[]>(
      `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
      { method: 'GET' }
    );
    if (result.success && result.data) {
      setSessions(result.data.filter((s) => s.organization_id === orgId));
      return true;
    }
    return false;
  }, [authFetch, orgId]);

  useEffect(() => {
    if (!orgId) return;

    const chargerDonnees = async () => {
      try {
        setLoading(true);
        setError(null);
        if (!(await chargerSessions())) {
          setError('Échec du chargement des sessions');
        }
      } catch (err) {
        setError('Échec du chargement des sessions');
      } finally {
        setLoading(false);
      }
    };

    chargerDonnees();
  }, [orgId, chargerSessions]);

  const gererSoumissionCreation = async (e: React.FormEvent) => {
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
        start_time: valeurDatetimeLocaleVersChaineIso(createForm.start_time),
        end_time: valeurDatetimeLocaleVersChaineIso(createForm.end_time),
        group_id: createForm.group_id,
        organization_id: orgId,
        model_allocation: selectedModelsForCreate,
      };

      const result = await authFetch<unknown>(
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
        setCreateForm(FORMULAIRE_CREATION_VIDE);
        setSelectedModelsForCreate([]);
        setError(null);
        await chargerSessions();
      } else {
        setError(result.error || 'Échec de la création de la session');
      }
    } catch (err) {
      setError('Erreur lors de la création de la session');
    }
  };

  const gererOuvertureEdition = (session: Session) => {
    setEditingSession(session);
    setEditForm({
      description: session.description || '',
      start_time: chaineIsoVersValeurDatetimeLocale(session.start_time),
      end_time: chaineIsoVersValeurDatetimeLocale(session.end_time),
      status: session.status || 'En cours',
    });
    setIsEditSheetOpen(true);
  };

  const gererSoumissionEdition = async (e: React.FormEvent) => {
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

    // B5 : remettre "En cours" une session dont la date de fin est déjà passée ne change rien à
    // l'affichage (estSessionReellementTerminee retombe sur end_time) ni aux filtres qui lisent le statut
    // brut en base — ça créerait une incohérence silencieuse. Pousser end_time dans le futur reste possible.
    if (editForm.status === 'En cours' && endDate <= new Date()) {
      setError('Impossible de remettre "En cours" une session dont la date de fin est déjà passée. Modifiez aussi la date de fin si besoin.');
      return;
    }

    try {
      const payload = {
        description: editForm.description,
        start_time: valeurDatetimeLocaleVersChaineIso(editForm.start_time),
        end_time: valeurDatetimeLocaleVersChaineIso(editForm.end_time),
        status: editForm.status,
      };

      const result = await authFetch<unknown>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/update/${editingSession._id}`,
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      );

      if (result.success) {
        alert('Session mise à jour');
        setIsEditSheetOpen(false);
        setEditingSession(null);
        setError(null);
        await chargerSessions();
      } else {
        setError(result.error || 'Échec de la mise à jour');
      }
    } catch (err) {
      setError('Erreur lors de la mise à jour');
    }
  };

  const gererSuppression = async (sessionId: string) => {
    if (!confirm('Êtes-vous sûr de vouloir supprimer cette session ? Cette action est irréversible.')) {
      return;
    }

    try {
      const result = await authFetch<unknown>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/delete/${sessionId}`,
        { method: 'DELETE' }
      );

      if (result.success) {
        alert('Session supprimée');
        await chargerSessions();
      } else {
        setError(result.error || 'Échec de la suppression');
      }
    } catch (err) {
      setError('Erreur lors de la suppression');
    }
  };

  if (!isSuperAdmin && !isAdmin) {
    return (
      <Card className="p-4 m-4 border shadow-md">
        <p className="text-red-600">Accès réservé aux Administrateurs</p>
      </Card>
    );
  }

  return (
    <Card className="p-4 m-4 border font-semibold shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <h2 className="text-2xl mb-4 p-2 border-b-2 border-black dark:border-gray-500">
        {isSuperAdmin ? 'Gestion des Sessions' : 'Gestion des Sessions (Votre Organisme)'}
      </h2>

      {error && <p className="text-red-600 mb-4">{error}</p>}

      {isSuperAdmin && organizations.length > 0 && (
        <div className="mb-4 flex items-center gap-2">
          <label htmlFor="org-select" className="font-semibold">Organisme:</label>
          <select
            id="org-select"
            value={selectedOrgId}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="border border-gray-300 rounded px-3 py-2 bg-white text-black dark:bg-gray-700 dark:text-white dark:border-gray-600"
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
            <SheetDescription className="sr-only">Nom, formateur, groupe, dates et modèles IA de la session.</SheetDescription>
          </SheetHeader>
          <form onSubmit={gererSoumissionCreation} className="space-y-4 mt-6">
            <div>
              <label htmlFor="session-nom" className="block font-semibold mb-2">Nom de la Session *</label>
              <input
                id="session-nom"
                type="text"
                value={createForm.session_name}
                onChange={(e) => setCreateForm({ ...createForm, session_name: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label htmlFor="session-description" className="block font-semibold mb-2">Description (optionnel)</label>
              <textarea
                id="session-description"
                value={createForm.description}
                onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                rows={3}
              />
            </div>

            <div>
              <label htmlFor="session-formateur" className="block font-semibold mb-2">Formateur *</label>
              <select
                id="session-formateur"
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
              <label htmlFor="session-groupe" className="block font-semibold mb-2">Groupe *</label>
              <select
                id="session-groupe"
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
              <label htmlFor="session-debut" className="block font-semibold mb-2">Date et heure de début *</label>
              <input
                id="session-debut"
                type="datetime-local"
                value={createForm.start_time}
                onChange={(e) => setCreateForm({ ...createForm, start_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label htmlFor="session-fin" className="block font-semibold mb-2">Date et heure de fin *</label>
              <input
                id="session-fin"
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
              ) : modelesAutorises.length === 0 ? (
                <p className="text-gray-500 text-sm">Aucun modèle IA autorisé pour cet organisme</p>
              ) : (
                <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white text-black">
                  {modelesAutorises.map((model) => (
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
                  ))}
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
        <p className="text-gray-600 dark:text-gray-400">Aucune session trouvée.</p>
      ) : (
        <div className="space-y-4">
          {sessions.map((session) => (
            <div key={session._id} className="border rounded p-4 bg-gray-50 dark:bg-gray-800 dark:border-gray-700">
              <div className="flex justify-between items-start mb-2">
                <div>
                  <h3 className="font-bold text-lg">{session.session_name}</h3>
                  <p className="text-sm text-gray-600 dark:text-gray-400">{session.description}</p>
                </div>
                <span className={`px-3 py-1 rounded text-white text-sm font-semibold ${
                  estSessionReellementTerminee(session) ? 'bg-gray-500' : 'bg-green-500'
                }`}>
                  {estSessionReellementTerminee(session) ? 'Terminé' : 'En cours'}
                </span>
              </div>

              <p className="text-sm mb-2">
                <strong>Formateur:</strong> {session.formateur_name}
              </p>
              <p className="text-sm mb-2">
                <strong>Début:</strong> {formaterDateHeure(session.start_time)}
              </p>
              <p className="text-sm mb-2">
                <strong>Fin:</strong> {formaterDateHeure(session.end_time)}
              </p>

              <div className="flex gap-2 mt-4">
                <Button
                  onClick={() => gererOuvertureEdition(session)}
                  className="bg-blue-500 text-white hover:bg-blue-600"
                >
                  Modifier
                </Button>
                <Button
                  onClick={() => gererSuppression(session._id)}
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
            <SheetDescription className="sr-only">Seuls la description, les dates et le statut sont modifiables.</SheetDescription>
          </SheetHeader>
          <form onSubmit={gererSoumissionEdition} className="space-y-4 mt-6">
            <div>
              <label htmlFor="edition-description" className="block font-semibold mb-2">Description</label>
              <textarea
                id="edition-description"
                value={editForm.description}
                onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                rows={3}
              />
            </div>

            <div>
              <label htmlFor="edition-debut" className="block font-semibold mb-2">Date et heure de début *</label>
              <input
                id="edition-debut"
                type="datetime-local"
                value={editForm.start_time}
                onChange={(e) => setEditForm({ ...editForm, start_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label htmlFor="edition-fin" className="block font-semibold mb-2">Date et heure de fin *</label>
              <input
                id="edition-fin"
                type="datetime-local"
                value={editForm.end_time}
                onChange={(e) => setEditForm({ ...editForm, end_time: e.target.value })}
                className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
                required
              />
            </div>

            <div>
              <label htmlFor="edition-statut" className="block font-semibold mb-2">Statut</label>
              <select
                id="edition-statut"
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

export default SessionsManagement;
