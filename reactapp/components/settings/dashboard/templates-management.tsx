"use client";

import React, { useState, useEffect } from 'react';
import { ModeleActif } from "@/lib/types-api";
import { SessionTemplate } from '@/types';
import { Card } from '@/components/ui/Card';
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useOrgPreferences } from '@/hooks/useOrgPreferences';
import { useUser } from "@/components/user/UserContext";
import { libelleTypeTemplate } from "@/lib/templates";
import { CloneSessionTemplateRequest, sessionTemplateService } from "@/services/sessionTemplateService";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { ModelOption, Organization } from "./templates-management/types";
import TemplateForm, { DonneesTemplate } from "./templates-management/formulaire-template";
import CloneTemplateForm from "./templates-management/formulaire-clonage";

const TemplatesManagement: React.FC = () => {
  const [templates, setTemplates] = useState<SessionTemplate[]>([]);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string>('');
  const [availableModels, setAvailableModels] = useState<ModelOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isCreateSheetOpen, setIsCreateSheetOpen] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState<SessionTemplate | null>(null);
  const [cloningTemplate, setCloningTemplate] = useState<SessionTemplate | null>(null);
  const authFetch = useAuthFetch();
  const { user } = useUser();

  const isSuperAdmin = user?.roles?.includes('SuperAdmin');
  const isAdmin = user?.roles?.includes('Admin');
  const canManage = isSuperAdmin || isAdmin;
  // Un Formateur seul ne crée une session que pour lui-même (le serveur l'impose aussi)
  const lockedFormateur = user?.roles?.includes('Formateur') && !canManage
    ? {
        id: user.id ?? user._id,
        label: `${user.prenom || ''} ${user.nom || ''} (${user.email})`.trim(),
      }
    : undefined;

  // Récupère les organismes (SuperAdmin uniquement)
  useEffect(() => {
    if (!isSuperAdmin) return;

    const recupererOrganismes = async () => {
      try {
        const result = await authFetch<Organization[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          // Convertit nom → name
          const mappedOrgs = result.data.map((org) => ({
            ...org,
            name: org.nom || org.name || 'Sans nom'
          }));

          setOrganizations(mappedOrgs);
          if (mappedOrgs.length > 0) {
            setSelectedOrgId((precedent) => precedent || mappedOrgs[0]._id);
          }
        }
      } catch (err) {
        console.error('Échec du chargement des organismes :', err);
      }
    };

    recupererOrganismes();
  }, [isSuperAdmin, authFetch]);

  // Récupère les modèles IA disponibles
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
            name: m.display_name || m.name || ''
          }));
          setAvailableModels(models);
        }
      } catch (err) {
        console.error('Échec du chargement des modèles IA :', err);
      }
    };

    recupererModeles();
  }, [authFetch]);

  // Récupère les modèles autorisés de l'organisme via le hook
  const relevantOrgId = isSuperAdmin ? selectedOrgId : user?.organism_id;
  const { allowedModels: orgAllowedModels } = useOrgPreferences(relevantOrgId);

  // Récupère les templates
  useEffect(() => {
    const recupererTemplates = async () => {
      try {
        setLoading(true);
        setError(null);

        // SuperAdmin : aucun filtre par organisme (voit tout), Admin : filtre selon son organisme
        const orgIdFilter = isSuperAdmin ? undefined : user?.organism_id;
        const fetchedTemplates = await sessionTemplateService.getAllTemplates(
          orgIdFilter
        );
        setTemplates(fetchedTemplates);
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Échec du chargement des templates';
        setError(msg);
      } finally {
        setLoading(false);
      }
    };

    if (user) {
      recupererTemplates();
    }
  }, [user, isSuperAdmin]);

  // Recharge les templates après une écriture (SuperAdmin : sans filtre, Admin : filtre par organisme)
  const rechargerTemplates = async () => {
    const updatedTemplates = await sessionTemplateService.getAllTemplates(
      isSuperAdmin ? undefined : user?.organism_id
    );
    setTemplates(updatedTemplates);
  };

  const gererCreationTemplate = async (formData: DonneesTemplate) => {
    try {
      // Le formulaire de création renseigne toujours le nom et le type ; les valeurs par défaut ne servent qu'au typage
      const payload = {
        ...formData,
        name: formData.name ?? '',
        template_type: formData.template_type ?? 'video_course',
        organization_id: isSuperAdmin ? selectedOrgId : user?.organism_id,
      };

      await sessionTemplateService.createTemplate(payload);
      setIsCreateSheetOpen(false);

      await rechargerTemplates();
      alert('Template créé avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec de la création du template';
      alert(`Erreur : ${msg}`);
      // Relancée pour que TemplateForm garde le panneau ouvert et la saisie
      throw err;
    }
  };

  const gererMiseAJourTemplate = async (templateId: string, formData: DonneesTemplate) => {
    try {
      await sessionTemplateService.updateTemplate(templateId, formData);
      setEditingTemplate(null);

      await rechargerTemplates();
      alert('Template mis à jour avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec de la mise à jour du template';
      alert(`Erreur : ${msg}`);
      // Relancée pour que TemplateForm garde le panneau ouvert et la saisie
      throw err;
    }
  };

  const gererSuppressionTemplate = async (templateId: string) => {
    if (!confirm('Êtes-vous sûr de vouloir supprimer ce template ?')) return;

    try {
      await sessionTemplateService.deleteTemplate(templateId);

      await rechargerTemplates();
      alert('Template supprimé avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec de la suppression du template';
      alert(`Erreur : ${msg}`);
    }
  };

  const gererClonageTemplate = async (
    templateId: string,
    cloneData: CloneSessionTemplateRequest
  ) => {
    try {
      await sessionTemplateService.cloneTemplate(templateId, cloneData);
      setCloningTemplate(null);
      alert('Session créée depuis le template avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec du clonage du template';
      alert(`Erreur : ${msg}`);
    }
  };

  // SuperAdmin : la liste suit le dropdown (templates de l'organisme choisi + templates globaux).
  // Admin : déjà filtré côté serveur sur son organisme.
  const visibleTemplates = isSuperAdmin && selectedOrgId
    ? templates.filter((t) => !t.organization_id || t.organization_id === selectedOrgId)
    : templates;

  if (loading) {
    return <p className="p-4">Chargement des templates...</p>;
  }

  return (
    <Card className="p-4 m-4 border font-semibold shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <div className="flex justify-between items-center mb-4 pb-4 border-b-2 border-black dark:border-gray-500">
        <h2 className="text-2xl">Gestion des Templates de Session</h2>
        {canManage && (
          <Sheet open={isCreateSheetOpen} onOpenChange={setIsCreateSheetOpen}>
            <SheetTrigger asChild>
              <Button className="bg-green-600 text-white">+ Créer un Template</Button>
            </SheetTrigger>
            <SheetContent className="flex h-full flex-col overflow-hidden">
              <SheetHeader>
                <SheetTitle>Créer un nouveau template</SheetTitle>
                <SheetDescription className="sr-only">Nom, type, durée par défaut et modèles IA du template.</SheetDescription>
              </SheetHeader>
              <TemplateForm
                availableModels={availableModels}
                orgAllowedModels={orgAllowedModels}
                onSubmit={gererCreationTemplate}
                onClose={() => setIsCreateSheetOpen(false)}
              />
            </SheetContent>
          </Sheet>
        )}
      </div>

      {isSuperAdmin && organizations.length > 0 && (
        <div className="mb-4 flex items-center gap-2">
          <label htmlFor="org-select" className="font-semibold">Organisme:</label>
          <select
            id="org-select"
            value={selectedOrgId || ''}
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

      {error && <p className="text-red-500 mb-4">{error}</p>}

      {visibleTemplates.length === 0 ? (
        <p className="text-gray-500 dark:text-gray-400 italic">Aucun template disponible pour cet organisme.</p>
      ) : (
        <div className="space-y-2">
          {visibleTemplates.map((template) => (
            <div
              key={template._id}
              className="flex justify-between items-center p-3 border rounded-lg bg-gray-50 hover:bg-gray-100 dark:bg-gray-800 dark:hover:bg-gray-700 dark:border-gray-700"
            >
              <div className="flex-1">
                <h3 className="font-bold text-lg">{template.name}</h3>
                {template.description && (
                  <p className="text-sm text-gray-600 dark:text-gray-400">{template.description}</p>
                )}
                <div className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                  <span className="mr-3">Type : {libelleTypeTemplate(template.template_type)}</span>
                  <span>Durée: {template.default_duration} min</span>
                </div>
              </div>
              <div className="flex gap-2">
                <Sheet open={cloningTemplate?._id === template._id} onOpenChange={(open) => {
                  if (!open) setCloningTemplate(null);
                }}>
                  <SheetTrigger asChild>
                    <Button
                      className="bg-amber-600 text-white"
                      onClick={() => setCloningTemplate(template)}
                    >
                      Créer une session
                    </Button>
                  </SheetTrigger>
                  <SheetContent className="flex h-full flex-col overflow-hidden">
                    <SheetHeader>
                      <SheetTitle>Créer une session depuis un template</SheetTitle>
                      <SheetDescription className="sr-only">Organisme, groupe, formateur et dates de la session créée à partir de ce template.</SheetDescription>
                    </SheetHeader>
                    {cloningTemplate && (
                      <CloneTemplateForm
                        template={cloningTemplate}
                        userOrganismId={user?.organism_id}
                        isSuperAdmin={isSuperAdmin}
                        lockedFormateur={lockedFormateur}
                        organizations={organizations}
                        fallbackOrgId={selectedOrgId}
                        onSubmit={(cloneData) =>
                          gererClonageTemplate(cloningTemplate._id, cloneData)
                        }
                        onClose={() => setCloningTemplate(null)}
                      />
                    )}
                  </SheetContent>
                </Sheet>
                {canManage && (
                  <>
                    <Sheet open={editingTemplate?._id === template._id} onOpenChange={(open) => {
                      if (!open) setEditingTemplate(null);
                    }}>
                      <SheetTrigger asChild>
                        <Button
                          className="bg-blue-600 text-white"
                          onClick={() => setEditingTemplate(template)}
                        >
                          Éditer
                        </Button>
                      </SheetTrigger>
                      <SheetContent className="flex h-full flex-col overflow-hidden">
                        <SheetHeader>
                          <SheetTitle>Éditer template</SheetTitle>
                          <SheetDescription className="sr-only">Seuls la description, la durée par défaut et les modèles IA sont modifiables.</SheetDescription>
                        </SheetHeader>
                        {editingTemplate && (
                          <TemplateForm
                            template={editingTemplate}
                            availableModels={availableModels}
                            orgAllowedModels={orgAllowedModels}
                            onSubmit={(formData) =>
                              gererMiseAJourTemplate(editingTemplate._id, formData)
                            }
                            onClose={() => setEditingTemplate(null)}
                          />
                        )}
                      </SheetContent>
                    </Sheet>
                    <Button
                      className="bg-red-600 text-white"
                      onClick={() => gererSuppressionTemplate(template._id)}
                    >
                      Supprimer
                    </Button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};
export default TemplatesManagement;
