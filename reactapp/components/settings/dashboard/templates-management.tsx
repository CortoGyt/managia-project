"use client";

import React, { useState, useEffect } from 'react';
import { SessionTemplate } from '@/types';
import { Card } from '@/components/ui/Card';
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useGroups } from '@/hooks/useGroups';
import { useOrgPreferences } from '@/hooks/useOrgPreferences';
import { useUser } from "@/components/user/UserContext";
import { libelleTypeTemplate } from "@/lib/templates";
import { CloneSessionTemplateRequest, sessionTemplateService } from "@/services/sessionTemplateService";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

interface Organization {
  _id: string;
  name?: string; // issu de nom
  nom?: string;  // champ brut de l'API
}

interface ModelOption {
  id: string;
  name: string;
  model_type?: string;
}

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
          const mappedOrgs = result.data.map((org: any) => ({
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
        const result = await authFetch<any[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          const models = result.data.map((m: any) => ({
            id: m.model_id,
            name: m.display_name || m.name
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

  const gererCreationTemplate = async (formData: any) => {
    try {
      const payload = {
        ...formData,
        organization_id: isSuperAdmin ? selectedOrgId : user?.organism_id,
      };

      await sessionTemplateService.createTemplate(payload);
      setIsCreateSheetOpen(false);

      // Recharge les templates (SuperAdmin : sans filtre, Admin : filtre par organisme)
      const updatedTemplates = await sessionTemplateService.getAllTemplates(
        isSuperAdmin ? undefined : user?.organism_id
      );
      setTemplates(updatedTemplates);
      alert('Template créé avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec de la création du template';
      alert(`Erreur: ${msg}`);
    }
  };

  const gererMiseAJourTemplate = async (templateId: string, formData: any) => {
    try {
      await sessionTemplateService.updateTemplate(templateId, formData);
      setEditingTemplate(null);

      // Recharge les templates (SuperAdmin : sans filtre, Admin : filtre par organisme)
      const updatedTemplates = await sessionTemplateService.getAllTemplates(
        isSuperAdmin ? undefined : user?.organism_id
      );
      setTemplates(updatedTemplates);
      alert('Template mis à jour avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec de la mise à jour du template';
      alert(`Erreur: ${msg}`);
    }
  };

  const gererSuppressionTemplate = async (templateId: string) => {
    if (!confirm('Êtes-vous sûr de vouloir supprimer ce template ?')) return;

    try {
      await sessionTemplateService.deleteTemplate(templateId);

      // Recharge les templates (SuperAdmin : sans filtre, Admin : filtre par organisme)
      const updatedTemplates = await sessionTemplateService.getAllTemplates(
        isSuperAdmin ? undefined : user?.organism_id
      );
      setTemplates(updatedTemplates);
      alert('Template supprimé avec succès');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Échec de la suppression du template';
      alert(`Erreur: ${msg}`);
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
      alert(`Erreur: ${msg}`);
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
    <Card className="p-4 m-4 border font-semibold text-black dark:bg-white shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <div className="flex justify-between items-center mb-4 pb-4 border-b-2 border-black">
        <h2 className="text-2xl">Gestion des Templates de Session</h2>
        {canManage && (
          <Sheet open={isCreateSheetOpen} onOpenChange={setIsCreateSheetOpen}>
            <SheetTrigger asChild>
              <Button className="bg-green-600 text-white">+ Créer un Template</Button>
            </SheetTrigger>
            <SheetContent className="flex h-full flex-col overflow-hidden">
              <SheetHeader>
                <SheetTitle>Créer un nouveau template</SheetTitle>
              </SheetHeader>
              <TemplateForm
                organizations={organizations}
                selectedOrgId={selectedOrgId}
                availableModels={availableModels}
                orgAllowedModels={orgAllowedModels}
                onSubmit={gererCreationTemplate}
                onClose={() => setIsCreateSheetOpen(false)}
                isSuperAdmin={isSuperAdmin}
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

      {error && <p className="text-red-500 mb-4">{error}</p>}

      {visibleTemplates.length === 0 ? (
        <p className="text-gray-500 italic">Aucun template disponible pour cet organisme.</p>
      ) : (
        <div className="space-y-2">
          {visibleTemplates.map((template) => (
            <div
              key={template._id}
              className="flex justify-between items-center p-3 border rounded-lg bg-gray-50 hover:bg-gray-100"
            >
              <div className="flex-1">
                <h3 className="font-bold text-lg">{template.name}</h3>
                {template.description && (
                  <p className="text-sm text-gray-600">{template.description}</p>
                )}
                <div className="text-sm text-gray-500 mt-1">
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
                        </SheetHeader>
                        {editingTemplate && (
                          <TemplateForm
                            template={editingTemplate}
                            organizations={organizations}
                            selectedOrgId={selectedOrgId}
                            availableModels={availableModels}
                            orgAllowedModels={orgAllowedModels}
                            onSubmit={(formData) =>
                              gererMiseAJourTemplate(editingTemplate._id, formData)
                            }
                            onClose={() => setEditingTemplate(null)}
                            isSuperAdmin={isSuperAdmin}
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

interface TemplateFormProps {
  template?: SessionTemplate;
  organizations: Organization[];
  selectedOrgId: string;
  availableModels: ModelOption[];
  orgAllowedModels: string[];
  onSubmit: (data: any) => Promise<void>;
  onClose: () => void;
  isSuperAdmin?: boolean;
}

interface CloneTemplateFormProps {
  template: SessionTemplate;
  userOrganismId?: string;
  isSuperAdmin?: boolean;
  lockedFormateur?: { id: string; label: string };
  organizations?: Organization[];
  fallbackOrgId?: string;
  onSubmit: (data: CloneSessionTemplateRequest) => Promise<void>;
  onClose: () => void;
}

const CloneTemplateForm: React.FC<CloneTemplateFormProps> = ({
  template,
  userOrganismId,
  isSuperAdmin = false,
  lockedFormateur,
  organizations = [],
  fallbackOrgId,
  onSubmit,
  onClose,
}) => {
  const authFetch = useAuthFetch();
  // SuperAdmin : organisme du template, sinon (template global) organisme choisi dans le dropdown de la page
  const defaultScopedOrgId = isSuperAdmin ? (template.organization_id || fallbackOrgId || undefined) : userOrganismId;
  const [effectiveOrgId, setEffectiveOrgId] = useState<string | undefined>(defaultScopedOrgId);
  const { groups, isLoading: groupsLoading } = useGroups(effectiveOrgId);
  const [formateurs, setFormateurs] = useState<any[]>([]);
  const [formateursLoading, setFormateursLoading] = useState(false);
  const [selectedGroupId, setSelectedGroupId] = useState('');
  const [selectedFormateurId, setSelectedFormateurId] = useState(lockedFormateur?.id ?? '');
  const [startTime, setStartTime] = useState('');
  const [sessionName, setSessionName] = useState(template.name || '');
  const [description, setDescription] = useState(template.description || '');
  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    // Formateur seul : il est lui-même le formateur de la session, pas de liste à charger
    if (lockedFormateur) return;

    const recupererFormateurs = async () => {
      try {
        setFormateursLoading(true);
        const params = new URLSearchParams();
        if (effectiveOrgId) {
          params.append('organism_id', effectiveOrgId);
        }

        const query = params.toString();
        const url = `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/formaturs${query ? `?${query}` : ''}`;
        const result = await authFetch<any[]>(url, { method: 'GET' });

        if (result.success && result.data) {
          setFormateurs(result.data);
        } else {
          setFormateurs([]);
        }
      } catch (err) {
        setFormateurs([]);
      } finally {
        setFormateursLoading(false);
      }
    };

    recupererFormateurs();
  }, [authFetch, effectiveOrgId, lockedFormateur]);

  // Un groupe / formateur d'un autre organisme n'est plus valide quand l'organisme change
  useEffect(() => {
    setSelectedGroupId('');
    setSelectedFormateurId(lockedFormateur?.id ?? '');
  }, [effectiveOrgId, lockedFormateur]);

  const valider = () => {
    const newErrors: Record<string, string> = {};

    if (!selectedGroupId) newErrors.group = 'Le groupe est requis';
    if (!selectedFormateurId) newErrors.formateur = 'Le formateur est requis';
    if (!startTime) newErrors.startTime = 'La date de début est requise';

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!valider()) return;

    const startDate = new Date(startTime);
    if (Number.isNaN(startDate.getTime())) {
      setErrors({ startTime: 'Date de début invalide' });
      return;
    }

    await onSubmit({
      group_id: selectedGroupId,
      formateur_id: selectedFormateurId,
      start_time: startDate.toISOString(),
      session_name: sessionName.trim() || undefined,
      description: description.trim() || undefined,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="mt-4 flex flex-1 min-h-0 flex-col">
      <div className="flex-1 min-h-0 space-y-4 overflow-y-auto pr-1">
      {isSuperAdmin && (
        <div>
          <label className="block text-sm font-semibold mb-1">Organisme de la session</label>
          <p className="text-xs text-gray-600 mb-2">Les groupes et formateurs proposés dépendent de l&apos;organisme choisi.</p>
          <select
            value={effectiveOrgId || ''}
            onChange={(e) => setEffectiveOrgId(e.target.value || undefined)}
            className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          >
            <option value="">Sélectionner un organisme</option>
            {organizations.map((org) => (
              <option key={org._id} value={org._id}>
                {org.name || org.nom || 'Sans nom'}
              </option>
            ))}
          </select>
        </div>
      )}

      <div>
        <label className="block text-sm font-semibold mb-1">Nom de la session (optionnel)</label>
        <input
          type="text"
          value={sessionName}
          onChange={(e) => setSessionName(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          placeholder={template.name}
        />
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Description (optionnelle)</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          rows={3}
          placeholder={template.description || 'Description de la session'}
        />
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Groupe</label>
        <select
          value={selectedGroupId}
          onChange={(e) => setSelectedGroupId(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          disabled={groupsLoading}
        >
          <option value="">{groupsLoading ? 'Chargement...' : 'Sélectionner un groupe'}</option>
          {groups.map((group) => (
            <option key={group.id} value={group.id}>
              {group.name}
            </option>
          ))}
        </select>
        {errors.group && <p className="text-red-500 text-sm">{errors.group}</p>}
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Formateur</label>
        {lockedFormateur ? (
          <div className="w-full border rounded px-3 py-2 bg-gray-100 text-gray-700">{lockedFormateur.label}</div>
        ) : (
          <select
            value={selectedFormateurId}
            onChange={(e) => setSelectedFormateurId(e.target.value)}
            className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
            disabled={formateursLoading}
          >
            <option value="">{formateursLoading ? 'Chargement...' : 'Sélectionner un formateur'}</option>
            {formateurs.map((formateur) => (
              <option key={formateur.id} value={formateur.id}>
                {(formateur.prenom || '')} {(formateur.nom || '')} ({formateur.email || 'Email inconnu'})
              </option>
            ))}
          </select>
        )}
        {errors.formateur && <p className="text-red-500 text-sm">{errors.formateur}</p>}
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Date et heure de début</label>
        <input
          type="datetime-local"
          value={startTime}
          onChange={(e) => setStartTime(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
        />
        {errors.startTime && <p className="text-red-500 text-sm">{errors.startTime}</p>}
      </div>

      </div>

      <div className="mt-4 border-t bg-background pt-4">
        <div className="flex gap-2">
        <button
          type="submit"
          className="flex-1 bg-amber-600 text-white rounded px-4 py-2 hover:bg-amber-700"
        >
          Créer la session
        </button>
        <button
          type="button"
          onClick={onClose}
          className="flex-1 bg-gray-400 text-white rounded px-4 py-2 hover:bg-gray-500"
        >
          Annuler
        </button>
        </div>
      </div>
    </form>
  );
};

const TemplateForm: React.FC<TemplateFormProps> = ({
  template,
  organizations,
  selectedOrgId,
  availableModels,
  orgAllowedModels,
  onSubmit,
  onClose,
  isSuperAdmin = false,
}) => {
  const isEditing = !!template;
  const [name, setName] = useState(template?.name || '');
  const [description, setDescription] = useState(template?.description || '');
  const [templateType, setTemplateType] = useState(template?.template_type || 'video_course');
  const [defaultDuration, setDefaultDuration] = useState(template?.default_duration || 60);
  const [selectedModels, setSelectedModels] = useState<string[]>(
    template?.model_allocation || []
  );
  const [errors, setErrors] = useState<Record<string, string>>({});

  const valider = () => {
    const newErrors: Record<string, string> = {};

    if (!name.trim()) newErrors.name = 'Le nom est requis';
    if (defaultDuration <= 0) newErrors.duration = 'La durée doit être > 0';

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!valider()) return;

    try {
      const payload: any = {
        description: description.trim() || undefined,
        default_duration: defaultDuration,
        model_allocation: selectedModels,
      };

      // N'inclut les champs immuables qu'à la création (pas en édition, puisqu'ils sont immuables)
      if (!isEditing) {
        payload.name = name.trim();
        payload.template_type = templateType;
      }

      await onSubmit(payload);
      onClose();
    } catch (err) {
      // Erreur gérée par le parent ; ne pas fermer le modal en cas d'échec
    }
  };

  return (
    <form onSubmit={handleSubmit} className="mt-4 flex flex-1 min-h-0 flex-col">
      <div className="flex-1 min-h-0 space-y-4 overflow-y-auto pr-1">
      <div>
        <label className="block text-sm font-semibold mb-1">Nom du template</label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          disabled={isEditing}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          placeholder="ex : Template Cours Vidéo"
        />
        {isEditing && <p className="text-xs text-gray-500 mt-1">Le nom du template ne peut pas être modifié après la création</p>}
        {errors.name && <p className="text-red-500 text-sm">{errors.name}</p>}
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Description</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          placeholder="Description optionnelle"
          rows={3}
        />
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Type de template</label>
        <select
          value={templateType}
          onChange={(e) => setTemplateType(e.target.value as 'video_course' | 'text_course' | 'image_course')}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          disabled={isEditing}
        >
          <option value="video_course">{libelleTypeTemplate("video_course")}</option>
          <option value="text_course">{libelleTypeTemplate("text_course")}</option>
          <option value="image_course">{libelleTypeTemplate("image_course")}</option>
        </select>
        {isEditing && <p className="text-xs text-gray-500 mt-1">Le type de template ne peut pas être modifié après la création</p>}
      </div>

      <div>
        <label className="block text-sm font-semibold mb-1">Durée par défaut (minutes)</label>
        <input
          type="number"
          value={defaultDuration}
          onChange={(e) => setDefaultDuration(Math.max(1, parseInt(e.target.value) || 1))}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          min="1"
        />
        {errors.duration && <p className="text-red-500 text-sm">{errors.duration}</p>}
      </div>

      <div>
        <label className="block text-sm font-semibold mb-2">Modèles IA</label>
        <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white">
          {availableModels.filter((model) => orgAllowedModels.includes(model.id)).length === 0 ? (
            <p className="text-gray-500 text-sm">Aucun modèle IA autorisé pour cet organisme</p>
          ) : (
            availableModels.filter((model) => orgAllowedModels.includes(model.id)).map((model) => (
              <div key={model.id} className="flex items-center">
                <input
                  type="checkbox"
                  id={`model-${model.id}`}
                  checked={selectedModels.includes(model.id)}
                  onChange={(e) => {
                    if (e.target.checked) {
                      setSelectedModels([...selectedModels, model.id]);
                    } else {
                      setSelectedModels(selectedModels.filter((m) => m !== model.id));
                    }
                  }}
                  className="mr-2"
                />
                <label htmlFor={`model-${model.id}`} className="text-sm cursor-pointer">
                  {model.name}
                </label>
              </div>
            ))
          )}
        </div>
      </div>

      </div>

      <div className="mt-4 border-t bg-background pt-4">
        <div className="flex gap-2">
        <button
          type="submit"
          className="flex-1 bg-green-600 text-white rounded px-4 py-2 hover:bg-green-700"
        >
          {template ? 'Mettre à jour' : 'Créer'}
        </button>
        <button
          type="button"
          onClick={onClose}
          className="flex-1 bg-gray-400 text-white rounded px-4 py-2 hover:bg-gray-500"
        >
          Annuler
        </button>
        </div>
      </div>
    </form>
  );
};

export default TemplatesManagement;
