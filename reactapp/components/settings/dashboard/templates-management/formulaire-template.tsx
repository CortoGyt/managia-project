"use client";

import React, { useState } from 'react';
import { SessionTemplate } from '@/types';
import { libelleTypeTemplate } from "@/lib/templates";
import { ModelOption } from "./types";

// Données envoyées par le formulaire : le nom et le type seulement à la création (immuables ensuite)
export interface DonneesTemplate {
  name?: string;
  template_type?: 'video_course' | 'text_course' | 'image_course';
  description?: string;
  default_duration: number;
  model_allocation: string[];
}

interface TemplateFormProps {
  template?: SessionTemplate;
  availableModels: ModelOption[];
  orgAllowedModels: string[];
  onSubmit: (data: DonneesTemplate) => Promise<void>;
  onClose: () => void;
}

const TemplateForm: React.FC<TemplateFormProps> = ({
  template,
  availableModels,
  orgAllowedModels,
  onSubmit,
  onClose,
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
      const payload: DonneesTemplate = {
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
        <label htmlFor="template-nom" className="block text-sm font-semibold mb-1">Nom du template</label>
        <input
          id="template-nom"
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
        <label htmlFor="template-description" className="block text-sm font-semibold mb-1">Description</label>
        <textarea
          id="template-description"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full border rounded px-3 py-2 dark:bg-white dark:text-black"
          placeholder="Description optionnelle"
          rows={3}
        />
      </div>

      <div>
        <label htmlFor="template-type" className="block text-sm font-semibold mb-1">Type de template</label>
        <select
          id="template-type"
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
        <label htmlFor="template-duree" className="block text-sm font-semibold mb-1">Durée par défaut (minutes)</label>
        <input
          id="template-duree"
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
        <div className="border rounded px-3 py-2 space-y-2 max-h-48 overflow-y-auto bg-white text-black">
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

export default TemplateForm;
