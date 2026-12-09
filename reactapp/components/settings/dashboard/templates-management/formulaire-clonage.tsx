"use client";

import React, { useState, useEffect } from 'react';
import { FormateurApi } from "@/lib/types-api";
import { SessionTemplate } from '@/types';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useGroups } from '@/hooks/useGroups';
import { CloneSessionTemplateRequest } from "@/services/sessionTemplateService";
import { Organization } from "./types";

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
  const [formateurs, setFormateurs] = useState<FormateurApi[]>([]);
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
        const result = await authFetch<FormateurApi[]>(url, { method: 'GET' });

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

export default CloneTemplateForm;
