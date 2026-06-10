"use client";

import React, { useEffect, useState } from 'react';
import { Loader2, AlertCircle, CheckCircle2 } from 'lucide-react';
import { useAuthFetch } from '@/hooks/useAuthFetch';
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";

interface Model {
  model_id: string;
  display_name: string;
  type: 'text' | 'image' | 'video';
  description: string;
  provider: string;
  is_active: boolean;
}

interface ModelsByType {
  [key: string]: Model[];
}

const ModelsConfig = () => {
  const [models, setModels] = useState<ModelsByType>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncStatus, setSyncStatus] = useState<'idle' | 'success' | 'error'>('idle');
  const authFetch = useAuthFetch();

  const fetchModels = async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/admin/models-config`,
        { method: 'GET' }
      );

      if (!result.success) {
        throw new Error(result.error || 'Failed to fetch models');
      }

      // Group models by type
      const grouped: ModelsByType = {
        text: [],
        image: [],
        video: [],
      };

      const models = Array.isArray(result.data) ? result.data : [];
      models.forEach((model: Model) => {
        if (grouped[model.type]) {
          grouped[model.type].push(model);
        }
      });

      setModels(grouped);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error loading models');
      console.error('Error fetching models:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchModels();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleModel = async (modelId: string, newState: boolean) => {
    // Optimistic update
    const updatedModels = { ...models };
    for (const type in updatedModels) {
      updatedModels[type] = updatedModels[type].map(m =>
        m.model_id === modelId ? { ...m, is_active: newState } : m
      );
    }
    setModels(updatedModels);

    setSyncing(true);
    setSyncStatus('idle');
    try {
      const result = await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/admin/models-config/toggle`,
        {
          method: 'POST',
          body: JSON.stringify({ model_id: modelId, is_active: newState }),
        }
      );

      if (!result.success) {
        throw new Error(result.error || 'Failed to update model');
      }

      setSyncStatus('success');
      setTimeout(() => setSyncStatus('idle'), 3000);
    } catch (err) {
      // Revert on error
      await fetchModels();
      setError(err instanceof Error ? err.message : 'Error updating model');
      setSyncStatus('error');
    } finally {
      setSyncing(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="w-6 h-6 animate-spin text-blue-600" />
        <span className="ml-2 text-gray-600 dark:text-gray-400">Chargement des modèles...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h3 className="text-lg font-semibold text-black dark:text-white">
          Configuration des Modèles d&apos;IA
        </h3>
        <p className="text-sm text-gray-600 dark:text-gray-400">
          Activez ou désactivez les modèles disponibles pour la génération de contenu
        </p>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
          <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400" />
          <span className="text-sm text-red-600 dark:text-red-400">{error}</span>
        </div>
      )}

      {syncStatus === 'success' && (
        <div className="flex items-center gap-2 p-4 bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg">
          <CheckCircle2 className="w-5 h-5 text-green-600 dark:text-green-400" />
          <span className="text-sm text-green-600 dark:text-green-400">Configuration sauvegardée</span>
        </div>
      )}

      {/* Models by Type */}
      {['text', 'image', 'video'].map((type) => (
        <div key={type} className="space-y-3">
          <h4 className="font-semibold text-black dark:text-white capitalize">
            {type === 'text' && 'Modèles Texte'}
            {type === 'image' && 'Modèles Image'}
            {type === 'video' && 'Modèles Vidéo'}
          </h4>

          {models[type] && models[type].length > 0 ? (
            <div className="space-y-2">
              {models[type].map((model) => (
                <Card
                  key={model.model_id}
                  className="p-4 bg-gray-50 dark:bg-gray-700 border-gray-200 dark:border-gray-600 flex items-start justify-between"
                >
                  <div className="flex-1">
                    <h5 className="font-medium text-black dark:text-white">
                      {model.display_name}
                    </h5>
                    <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                      {model.description}
                    </p>
                    <p className="text-xs text-gray-500 dark:text-gray-500 mt-1">
                      Provider: {model.provider}
                    </p>
                  </div>
                  <label className="flex items-center gap-2 cursor-pointer ml-4">
                    <input
                      type="checkbox"
                      checked={model.is_active}
                      onChange={(e) => toggleModel(model.model_id, e.target.checked)}
                      disabled={syncing}
                      className="w-5 h-5 cursor-pointer"
                    />
                    <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
                      {model.is_active ? 'Actif' : 'Inactif'}
                    </span>
                  </label>
                </Card>
              ))}
            </div>
          ) : (
            <p className="text-sm text-gray-500 dark:text-gray-400 p-4">
              Aucun modèle disponible
            </p>
          )}
        </div>
      ))}
    </div>
  );
};

export default ModelsConfig;
