"use client";

import { useCallback, useEffect, useState } from 'react';
import { Loader2, AlertCircle, CheckCircle2, Zap } from 'lucide-react';
import { useAuthFetch } from '@/hooks/useAuthFetch';
import { useUser } from '@/components/user/UserContext';
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { libelleTypeModele } from "@/lib/modeles";

interface Model {
  model_id: string;
  display_name: string;
  type: 'text' | 'image' | 'video';
  description?: string;
  provider?: string;
  is_active: boolean;
  disabled_reason?: string;
  disabled_by?: string;
  disabled_at?: string;
}

interface DisableDialogState {
  modelId: string;
  isOpen: boolean;
  reason: string;
  loading: boolean;
}

const ModelsConfig = () => {
  const { user: currentUser } = useUser();
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [disableDialog, setDisableDialog] = useState<DisableDialogState>({
    modelId: '',
    isOpen: false,
    reason: '',
    loading: false,
  });
  const authFetch = useAuthFetch();

  const recupererModeles = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await authFetch<Model[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/admin/models-config`,
        { method: 'GET' }
      );

      if (!result.success) {
        throw new Error(result.error || 'Échec du chargement des modèles IA');
      }

      setModels(Array.isArray(result.data) ? result.data : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erreur lors du chargement des modèles IA');
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    if (currentUser?.roles?.includes("SuperAdmin")) {
      recupererModeles();
    }
  }, [currentUser, recupererModeles]);

  if (!currentUser || !currentUser.roles?.includes("SuperAdmin")) {
    return null;
  }

  const gererBasculeModele = (model: Model) => {
    if (model.is_active) {
      setDisableDialog({
        modelId: model.model_id,
        isOpen: true,
        reason: '',
        loading: false,
      });
    } else {
      effectuerBascule(model.model_id, true, '');
    }
  };

  const gererConfirmationDesactivation = () => {
    if (!disableDialog.reason.trim()) {
      setError('Veuillez indiquer le motif de la désactivation de ce modèle IA');
      return;
    }
    effectuerBascule(disableDialog.modelId, false, disableDialog.reason);
  };

  const effectuerBascule = async (
    modelId: string,
    isActive: boolean,
    reason: string
  ) => {
    try {
      setDisableDialog((prev) => ({ ...prev, loading: true }));
      setError(null);
      setSuccessMessage(null);

      const result = await authFetch<Model>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/admin/models-config/toggle`,
        {
          method: 'POST',
          body: JSON.stringify({
            model_id: modelId,
            is_active: isActive,
            disabled_reason: reason,
          }),
        }
      );

      if (!result.success) {
        throw new Error(result.error || 'Échec de la mise à jour du modèle IA');
      }

      setModels((prev) =>
        prev.map((m) =>
          m.model_id === modelId
            ? {
                ...m,
                is_active: isActive,
                disabled_reason: isActive ? undefined : reason,
                disabled_by: isActive ? undefined : currentUser?.email,
                disabled_at: isActive ? undefined : new Date().toISOString(),
              }
            : m
        )
      );

      setSuccessMessage(
        `Modèle IA ${isActive ? 'activé' : 'désactivé'} avec succès`
      );
      setTimeout(() => setSuccessMessage(null), 5000);

      setDisableDialog({
        modelId: '',
        isOpen: false,
        reason: '',
        loading: false,
      });
    } catch (err) {
      const errorMsg =
        err instanceof Error ? err.message : "Erreur lors du changement d'état du modèle IA";
      setError(errorMsg);
    } finally {
      setDisableDialog((prev) => ({ ...prev, loading: false }));
    }
  };

  const gererFermetureDialogue = () => {
    setDisableDialog({
      modelId: '',
      isOpen: false,
      reason: '',
      loading: false,
    });
  };

  if (loading) {
    return (
      <Card className="p-6">
        <div className="flex items-center justify-center gap-2">
          <Loader2 className="h-5 w-5 animate-spin" />
          <p>Chargement de la configuration des modèles IA...</p>
        </div>
      </Card>
    );
  }

  const activeModels = models.filter((m) => m.is_active);
  const inactiveModels = models.filter((m) => !m.is_active);

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h2 className="text-2xl font-bold">Configuration des Modèles IA</h2>
        <p className="text-sm text-gray-600 dark:text-gray-400">
          Activez ou désactivez les modèles IA disponibles. Réservé aux super administrateurs.
        </p>
      </div>

      {error && (
        <Card className="p-4 border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-red-900 dark:text-red-200">Erreur</p>
              <p className="text-sm text-red-800 dark:text-red-300">{error}</p>
            </div>
          </div>
        </Card>
      )}

      {successMessage && (
        <Card className="p-4 border-green-200 bg-green-50 dark:bg-green-950/40 dark:border-green-900">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-green-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-green-900 dark:text-green-200">Succès</p>
              <p className="text-sm text-green-800 dark:text-green-300">{successMessage}</p>
            </div>
          </div>
        </Card>
      )}

      <Card className="p-6 space-y-4">
        <div className="flex items-center gap-2 mb-4">
          <Zap className="h-5 w-5 text-green-600" />
          <h3 className="font-bold text-lg">Modèles IA actifs ({activeModels.length})</h3>
        </div>

        {activeModels.length > 0 ? (
          <div className="space-y-3">
            {activeModels.map((model) => (
              <div
                key={model.model_id}
                className="flex items-center justify-between p-4 border rounded-lg bg-green-50/30 border-green-200/50 hover:bg-green-50/50 dark:bg-gray-800 dark:border-green-900 dark:hover:bg-gray-700 transition-colors"
              >
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <p className="font-semibold">{model.display_name}</p>
                    <span className="text-xs bg-green-600/10 text-green-700 px-2 py-1 rounded-full border border-green-200 dark:bg-green-900/40 dark:text-green-300 dark:border-green-800">
                      {libelleTypeModele(model.type)}
                    </span>
                  </div>
                  <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                    {model.description || model.provider}
                  </p>
                </div>
                <Button
                  onClick={() => gererBasculeModele(model)}
                  variant="outline"
                  className="border-red-200 text-red-600 hover:bg-red-50 hover:text-red-700 dark:border-red-900 dark:text-red-400 dark:hover:bg-red-950/40 dark:hover:text-red-300"
                >
                  Désactiver
                </Button>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-center py-6 text-gray-600 dark:text-gray-400">
            Aucun modèle IA actif
          </p>
        )}
      </Card>

      {inactiveModels.length > 0 && (
        <Card className="p-6 space-y-4">
          <h3 className="font-bold text-lg">Modèles IA désactivés ({inactiveModels.length})</h3>

          <div className="space-y-3">
            {inactiveModels.map((model) => (
              <div
                key={model.model_id}
                className="flex items-center justify-between p-4 border rounded-lg bg-red-50/30 border-red-200/50 hover:bg-red-50/50 dark:bg-gray-800 dark:border-red-900 dark:hover:bg-gray-700 transition-colors"
              >
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <p className="font-semibold text-gray-600 dark:text-gray-300">{model.display_name}</p>
                    <span className="text-xs bg-red-600/10 text-red-700 px-2 py-1 rounded-full border border-red-200 dark:bg-red-900/40 dark:text-red-300 dark:border-red-800">
                      {libelleTypeModele(model.type)}
                    </span>
                    <span className="text-xs bg-gray-600/10 text-gray-600 px-2 py-1 rounded-full dark:bg-gray-700 dark:text-gray-300">
                      Désactivé
                    </span>
                  </div>
                  {model.disabled_reason && (
                    <p className="text-sm text-red-700 dark:text-red-400 mt-2">
                      <strong>Motif :</strong> {model.disabled_reason}
                    </p>
                  )}
                  {model.disabled_by && (
                    <p className="text-xs text-gray-600 dark:text-gray-400 mt-1">
                      Désactivé par {model.disabled_by}
                      {model.disabled_at && ` le ${new Date(model.disabled_at).toLocaleDateString()}`}
                    </p>
                  )}
                </div>
                <Button
                  onClick={() => gererBasculeModele(model)}
                  className="bg-green-600 hover:bg-green-700 text-white"
                >
                  Réactiver
                </Button>
              </div>
            ))}
          </div>
        </Card>
      )}

      {disableDialog.isOpen && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <Card className="w-full max-w-md p-6 space-y-4">
            <div>
              <h3 className="font-bold text-lg">Désactiver le modèle IA</h3>
              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
                Vous êtes sur le point de désactiver ce modèle IA. Indiquez le motif de cette action.
              </p>
            </div>

            <div>
              <label className="text-sm font-semibold block mb-2">
                Motif de la désactivation <span className="text-red-600">*</span>
              </label>
              <textarea
                value={disableDialog.reason}
                onChange={(e) =>
                  setDisableDialog((prev) => ({
                    ...prev,
                    reason: e.target.value,
                  }))
                }
                placeholder="ex : EdenAI ne prend plus en charge ce modèle, problèmes de performance, etc."
                className="w-full p-3 border rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none bg-white text-black placeholder:text-gray-500"
                rows={4}
                disabled={disableDialog.loading}
              />
              <p className="text-xs text-gray-600 dark:text-gray-400 mt-1">
                {disableDialog.reason.length} caractère{disableDialog.reason.length > 1 ? "s" : ""}
              </p>
            </div>

            <div className="flex gap-3 justify-end pt-4">
              <Button
                variant="outline"
                onClick={gererFermetureDialogue}
                disabled={disableDialog.loading}
              >
                Annuler
              </Button>
              <Button
                onClick={gererConfirmationDesactivation}
                disabled={!disableDialog.reason.trim() || disableDialog.loading}
                className="bg-red-600 hover:bg-red-700 text-white"
              >
                {disableDialog.loading ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Désactivation...
                  </>
                ) : (
                  "Confirmer la désactivation"
                )}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};

export default ModelsConfig;
