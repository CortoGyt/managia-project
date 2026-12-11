"use client";

import React, { useState, useEffect } from 'react';
import { Session } from '@/types';
import { Card } from '@/components/ui/Card';
import { Button } from "@/components/ui/button";
import { useOrgPreferences } from "@/hooks/useOrgPreferences";
import { useUser } from "@/components/user/UserContext";
import { useGroups } from "@/hooks/useGroups";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { formaterDateHeure, chaineIsoVersValeurDatetimeLocale, estSessionReellementTerminee } from "@/lib/utils";
import { FormulaireEdition, formulaireCreationVide } from "./sessions-management/types";
import { useGestionSessions } from "./sessions-management/use-gestion-sessions";
import FormulaireCreationSession from "./sessions-management/formulaire-creation";
import FormulaireEditionSession from "./sessions-management/formulaire-edition";

/**
 * Gestion des sessions (création, modification, suppression) pour le SuperAdmin et l'Admin.
 *
 * L'Admin gère l'organisme auquel il appartient ; le SuperAdmin choisit l'organisme dans un sélecteur.
 * Données et appels à l'API : use-gestion-sessions.ts ; formulaires : sessions-management/.
 */
const SessionsManagement: React.FC = () => {
  const { user } = useUser();
  const isSuperAdmin = !!user?.roles?.includes('SuperAdmin');
  const isAdmin = !!user?.roles?.includes('Admin');

  const {
    orgId,
    organizations,
    selectedOrgId,
    setSelectedOrgId,
    formateurs,
    availableModels,
    sessions,
    loading,
    error,
    setError,
    rechargerSessions,
    creerSession,
    mettreAJourSession,
    supprimerSession,
  } = useGestionSessions({ estSuperAdmin: isSuperAdmin, organismeUtilisateur: user?.organism_id });

  const { groups } = useGroups(orgId);
  const { allowedModels: orgAllowedModels, isLoading: orgPreferencesLoading } = useOrgPreferences(orgId);
  const modelesAutorises = availableModels.filter((model) => orgAllowedModels.includes(model.id));

  const [isCreateSheetOpen, setIsCreateSheetOpen] = useState(false);
  const [createForm, setCreateForm] = useState(formulaireCreationVide);
  const [selectedModelsForCreate, setSelectedModelsForCreate] = useState<string[]>([]);
  const [editingSession, setEditingSession] = useState<Session | null>(null);
  const [isEditSheetOpen, setIsEditSheetOpen] = useState(false);
  const [editForm, setEditForm] = useState<FormulaireEdition>({ description: '', start_time: '', end_time: '', status: '' });

  // Retire les modèles sélectionnés qui ne sont plus autorisés pour l'organisme
  useEffect(() => {
    setSelectedModelsForCreate((prev) => prev.filter((modelId) => orgAllowedModels.includes(modelId)));
  }, [orgAllowedModels]);

  // Changement d'organisme : on vide le formateur et le groupe déjà choisis dans le formulaire de création,
  // sinon on pourrait créer une session rattachée au nouvel organisme avec un formateur ou un groupe de l'ancien
  // (le backend ne vérifie pas cette cohérence).
  useEffect(() => {
    setCreateForm((prev) => ({ ...prev, formateur_id: '', group_id: '' }));
  }, [orgId]);

  const gererSoumissionCreation = async (e: React.FormEvent) => {
    e.preventDefault();
    const resultat = await creerSession(createForm, selectedModelsForCreate);
    if (!resultat.ok) {
      setError(resultat.message);
      return;
    }
    alert('Session créée avec succès');
    setIsCreateSheetOpen(false);
    setCreateForm(formulaireCreationVide());
    setSelectedModelsForCreate([]);
    setError(null);
    await rechargerSessions().catch(() => setError('Échec du chargement des sessions'));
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
    const resultat = await mettreAJourSession(editingSession._id, editForm);
    if (!resultat.ok) {
      setError(resultat.message);
      return;
    }
    alert('Session mise à jour');
    setIsEditSheetOpen(false);
    setEditingSession(null);
    setError(null);
    await rechargerSessions().catch(() => setError('Échec du chargement des sessions'));
  };

  const gererSuppression = async (sessionId: string) => {
    if (!confirm('Êtes-vous sûr de vouloir supprimer cette session ? Cette action est irréversible.')) {
      return;
    }
    const resultat = await supprimerSession(sessionId);
    if (!resultat.ok) {
      setError(resultat.message);
      return;
    }
    alert('Session supprimée');
    await rechargerSessions().catch(() => setError('Échec du chargement des sessions'));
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
          <FormulaireCreationSession
            formulaire={createForm}
            setFormulaire={setCreateForm}
            formateurs={formateurs}
            groupes={groups}
            modelesAutorises={modelesAutorises}
            chargementModeles={orgPreferencesLoading}
            modelesChoisis={selectedModelsForCreate}
            setModelesChoisis={setSelectedModelsForCreate}
            onSubmit={gererSoumissionCreation}
          />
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
          <FormulaireEditionSession formulaire={editForm} setFormulaire={setEditForm} onSubmit={gererSoumissionEdition} />
        </SheetContent>
      </Sheet>
    </Card>
  );
};

export default SessionsManagement;
