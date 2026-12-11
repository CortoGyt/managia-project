"use client";

import React, { useEffect, useState, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useQueryClient } from "react-query";
import { Loader2, AlertCircle, CheckCircle2, Save, ChevronDown } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { libelleTypeModele } from "@/lib/modeles";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";

interface Model {
  model_id: string;
  display_name: string;
  type: "text" | "image" | "video";
  description?: string;
  provider?: string;
  is_active?: boolean;
}

interface ModelsByType {
  text: Model[];
  image: Model[];
  video: Model[];
}

interface PreferencesResponse {
  organism_id: string;
  allowed_models?: string[];
  _id?: string;
}

interface Organisme {
  _id: string;
  nom: string;
  adresse?: string;
  ville?: string;
}

const ModelAllocationSettings: React.FC = () => {
  const { user: currentUser } = useUser();
  const authFetch = useAuthFetch();
  const queryClient = useQueryClient();

  // Gestion de l'état
  const [models, setModels] = useState<ModelsByType>({
    text: [],
    image: [],
    video: [],
  });

  const [selectedModels, setSelectedModels] = useState<{
    text: string[];
    image: string[];
    video: string[];
  }>({
    text: [],
    image: [],
    video: [],
  });

  const [activeTab, setActiveTab] = useState<"text" | "image" | "video">(
    "text"
  );
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [organisations, setOrganisations] = useState<Organisme[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [showOrgDropdown, setShowOrgDropdown] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [allowedModels, setAllowedModels] = useState<string[]>([]);
  const [disableWarningVisible, setDisableWarningVisible] = useState(true);

  // Récupère tous les modèles IA, groupés par type
  const recupererModeles = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const result = await authFetch<Model[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
        { method: "GET" }
      );

      if (!result.success || !result.data) {
        throw new Error(result.error || "Échec du chargement des modèles IA");
      }

      // Regroupe les modèles par type
      const grouped: ModelsByType = {
        text: [],
        image: [],
        video: [],
      };

      result.data.forEach((model: Model) => {
        if (grouped[model.type]) {
          grouped[model.type].push(model);
        }
      });

      setModels(grouped);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors du chargement des modèles IA");
    }
  }, [authFetch]);

  // Récupère tous les organismes pour le SuperAdmin
  const recupererOrganismes = useCallback(async () => {
    try {
      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        { method: "GET" }
      );

      if (result.success && result.data) {
        setOrganisations(result.data);
      }
    } catch (err) {
      console.error('Échec du chargement des organismes :', err);
      alert('Impossible de charger la liste des organismes.');
    }
  }, [authFetch]);

  // Récupère les préférences actuelles de l'organisme
  const recupererPreferences = useCallback(async (organizationId: string) => {
    try {
      const result = await authFetch<PreferencesResponse>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${organizationId}/preferences`,
        { method: "GET" }
      );

      if (result.success && result.data) {
        setAllowedModels(result.data.allowed_models || []);
      }
    } catch (err) {
      // N'affiche pas d'erreur si les préférences n'existent pas encore (première configuration)
      setAllowedModels([]);
    }
  }, [authFetch]);

  useEffect(() => {
    const nextSelected = {
      text: models.text.filter((m) => allowedModels.includes(m.model_id)).map((m) => m.model_id),
      image: models.image.filter((m) => allowedModels.includes(m.model_id)).map((m) => m.model_id),
      video: models.video.filter((m) => allowedModels.includes(m.model_id)).map((m) => m.model_id),
    };
    setSelectedModels(nextSelected);
  }, [allowedModels, models]);

  // Initialisation : charge les modèles et récupère l'identifiant de l'organisme
  useEffect(() => {
    const initialiserComposant = async () => {
      try {
        // Récupère l'identifiant de l'organisme depuis le contexte utilisateur
        const currentOrgId = currentUser?.organism_id;
        const isSuperAdmin = currentUser?.roles?.includes("SuperAdmin");

        // Pour le SuperAdmin : charge tous les organismes
        if (isSuperAdmin) {
          await recupererOrganismes();
          // Si le SuperAdmin a un organisme, on l'utilise ; sinon on met null pour la sélection via la liste déroulante
          if (currentOrgId) {
            setSelectedOrgId(currentOrgId);
            await recupererModeles();
            await recupererPreferences(currentOrgId);
          } else {
            // SuperAdmin sans organisme : il doit en sélectionner un dans la liste déroulante
            setSelectedOrgId(null);
            await recupererModeles();
            setAllowedModels([]);
          }
        } else {
          // Utilisateur standard : utilise l'organisme qui lui est affecté
          if (!currentOrgId) {
            setError("Identifiant de l'organisme introuvable");
            setLoading(false);
            return;
          }

          setSelectedOrgId(currentOrgId);

          await recupererModeles();
          await recupererPreferences(currentOrgId);
        }
      } finally {
        setLoading(false);
      }
    };

    initialiserComposant();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Gère la sélection de l'organisme
  const gererSelectionOrganisme = async (organisationId: string) => {
    try {
      setSelectedOrgId(organisationId);
      setShowOrgDropdown(false);
      setSearchQuery("");

      // Récupère les préférences de l'organisme sélectionné
      await recupererPreferences(organisationId);
    } catch (err) {
      setError("Échec du chargement des préférences de l'organisme sélectionné");
    }
  };

  // Gère le changement d'état de la case à cocher
  const gererBasculeDuModele = (modelId: string, type: "text" | "image" | "video") => {
    setSelectedModels((prev) => {
      const modelList = prev[type];
      const isSelected = modelList.includes(modelId);

      return {
        ...prev,
        [type]: isSelected
          ? modelList.filter((id) => id !== modelId)
          : [...modelList, modelId],
      };
    });
  };

  // Enregistre les préférences
  const gererEnregistrementPreferences = async () => {
    if (!selectedOrgId) {
      setError("Veuillez d'abord sélectionner un organisme");
      return;
    }

    try {
      setSaving(true);
      setError(null);
      setSuccessMessage(null);

      const result = await authFetch<PreferencesResponse>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${selectedOrgId}/preferences`,
        {
          method: "PUT",
          body: JSON.stringify({
            allowed_models: Array.from(new Set([
              ...selectedModels.text,
              ...selectedModels.image,
              ...selectedModels.video,
            ])),
          }),
        }
      );

      if (!result.success) {
        throw new Error(result.error || "Échec de l'enregistrement des préférences");
      }

      setSuccessMessage("Allocations de modèles IA enregistrées avec succès.");
      queryClient.invalidateQueries(['org-preferences', selectedOrgId]);
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de l'enregistrement des préférences");
    } finally {
      setSaving(false);
    }
  };

  // Efface toutes les sélections de l'onglet courant
  const gererViderOnglet = () => {
    setSelectedModels((prev) => ({
      ...prev,
      [activeTab]: [],
    }));
  };

  if (loading) {
    return (
      <Card className="p-6">
        <div className="flex items-center justify-center gap-2">
          <Loader2 className="h-5 w-5 animate-spin" />
          <p>Chargement des paramètres d&apos;allocation des modèles IA...</p>
        </div>
      </Card>
    );
  }

  const currentModels = models[activeTab] || [];
  const currentSelected = selectedModels[activeTab] || [];

  return (
    <div className="w-full space-y-6">
      {/* En-tête */}
      <div>
        <h2 className="text-2xl font-bold">Allocation des Modèles IA</h2>
        <p className="text-sm text-muted-foreground mt-1">
          Sélectionnez les modèles IA disponibles pour votre organisme
        </p>
      </div>

      {/* Sélecteur d'organisme (SuperAdmin uniquement) */}
      {currentUser?.roles?.includes("SuperAdmin") && (
        <Card className="p-4 bg-card border border-border">
          <div className="space-y-3">
            <label className="text-sm font-semibold text-foreground">
              Sélectionner un organisme
            </label>

            <DropdownMenu open={showOrgDropdown} onOpenChange={setShowOrgDropdown}>
              <DropdownMenuTrigger asChild>
                <button className="w-full px-4 py-2 border rounded-lg text-left bg-background hover:bg-muted flex items-center justify-between">
                  <span className="text-sm">
                    {selectedOrgId
                      ? organisations.find((o) => o._id === selectedOrgId)?.nom ||
                        "Sélectionner un organisme"
                      : "Sélectionner un organisme"}
                  </span>
                  <ChevronDown className={`h-4 w-4 transition-transform ${showOrgDropdown ? 'rotate-180' : ''}`} />
                </button>
              </DropdownMenuTrigger>

              <DropdownMenuContent className="w-[--radix-dropdown-menu-trigger-width] max-h-96 overflow-y-auto p-0">
                {/* Champ de recherche */}
                <div className="p-3 border-b sticky top-0 bg-popover">
                  <input
                    type="text"
                    placeholder="Rechercher un organisme..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => e.stopPropagation()}
                    className="w-full px-3 py-2 border rounded text-sm bg-background text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                </div>

                {/* Liste des organismes */}
                {organisations
                  .filter(
                    (org) =>
                      org.nom
                        .toLowerCase()
                        .includes(searchQuery.toLowerCase()) ||
                      org.adresse
                        ?.toLowerCase()
                        .includes(searchQuery.toLowerCase())
                  )
                  .map((org) => (
                    <DropdownMenuItem
                      key={org._id}
                      onClick={() => gererSelectionOrganisme(org._id)}
                      className={`flex-col items-start px-4 py-2 cursor-pointer ${
                        selectedOrgId === org._id
                          ? "bg-primary/10 border-l-4 border-l-primary"
                          : ""
                      }`}
                    >
                      <p className="text-sm font-medium">{org.nom}</p>
                      {org.adresse && (
                        <p className="text-xs text-muted-foreground">{org.adresse}</p>
                      )}
                      {org.ville && (
                        <p className="text-xs text-muted-foreground">{org.ville}</p>
                      )}
                    </DropdownMenuItem>
                  ))}

                {organisations.filter(
                  (org) =>
                    org.nom
                      .toLowerCase()
                      .includes(searchQuery.toLowerCase()) ||
                    org.adresse
                      ?.toLowerCase()
                      .includes(searchQuery.toLowerCase())
                ).length === 0 && (
                  <p className="text-center text-sm text-muted-foreground py-4">
                    Aucun organisme trouvé
                  </p>
                )}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </Card>
      )}

      {/* Affiche un message si le SuperAdmin n'a pas d'organisme et n'en a pas sélectionné */}
      {currentUser?.roles?.includes("SuperAdmin") &&
        !selectedOrgId &&
        organisations.length > 0 && (
          <Card className="p-4 border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-900">
            <div className="flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
              <div>
                <p className="font-semibold text-amber-900 dark:text-amber-200">
                  Sélectionnez un organisme
                </p>
                <p className="text-sm text-amber-800 dark:text-amber-300">
                  Vous êtes super administrateur. Sélectionnez un organisme dans la liste
                  ci-dessus pour lui allouer des modèles IA.
                </p>
              </div>
            </div>
          </Card>
        )}

      {/* Message d'erreur */}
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

      {/* Message de succès */}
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

      {/* Bandeau d'avertissement sur l'arrêt de modèles */}
      {disableWarningVisible && (
        <Card className="p-4 border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-900">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <p className="font-semibold text-amber-900 dark:text-amber-200">
                Mises à jour des modèles EdenAI
              </p>
              <p className="text-sm text-amber-800 dark:text-amber-300 mt-1">
                Certains modèles IA peuvent devenir indisponibles en raison de changements chez le fournisseur EdenAI. Contactez votre administrateur si l&apos;allocation d&apos;un modèle échoue à l&apos;exécution. Les modèles désactivés ne peuvent pas être alloués à de nouvelles sessions.
              </p>
            </div>
            <button
              onClick={() => setDisableWarningVisible(false)}
              className="text-amber-600 hover:text-amber-700 font-semibold text-sm mt-0.5"
            >
              ✕
            </button>
          </div>
        </Card>
      )}

      {/* Navigation par onglets */}
      <Card className="p-4">
        <div className="flex gap-2 border-b">
          {(["text", "image", "video"] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 font-semibold capitalize transition-colors ${
                activeTab === tab
                  ? "border-b-2 border-primary text-primary"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {`Modèles ${libelleTypeModele(tab)}`}
              <span className="ml-2 text-xs bg-primary/10 text-primary px-2 py-1 rounded">
                {selectedModels[tab].length} / {models[tab].length}
              </span>
            </button>
          ))}
        </div>
      </Card>

      {/* Résumé des modèles activés (affiché en haut) */}
      {currentSelected.length > 0 && (
        <Card className="p-4 border-primary/20 bg-primary/5">
          <div className="space-y-3">
            <h4 className="font-semibold text-base">
              ✓ Modèles {libelleTypeModele(activeTab)} actifs
            </h4>
            <div className="flex flex-wrap gap-3">
              {currentSelected.map((modelId) => {
                // Récupère le modèle dans ceux de l'onglet courant, ou dans tous les modèles s'il est introuvable
                let model = currentModels.find((m) => m.model_id === modelId);
                if (!model) {
                  // Cherche dans tous les tableaux de modèles s'il n'est pas dans l'onglet courant
                  model = [...models.text, ...models.image, ...models.video].find((m) => m.model_id === modelId);
                }
                // Correspondance des couleurs par type (cohérente avec l'onglet consommation)
                const obtenirCouleurType = (type?: string) => {
                  switch(type) {
                    case 'text':
                      return 'bg-gray-500/15 text-gray-700 border-gray-500/30 dark:bg-gray-700 dark:text-gray-200 dark:border-gray-600';
                    case 'image':
                      return 'bg-blue-500/15 text-blue-700 border-blue-500/30 dark:bg-blue-950/60 dark:text-blue-200 dark:border-blue-800';
                    case 'video':
                      return 'bg-purple-500/15 text-purple-700 border-purple-500/30 dark:bg-purple-950/60 dark:text-purple-200 dark:border-purple-800';
                    default:
                      return 'bg-primary/15 text-primary border-primary/30';
                  }
                };
                const displayName = model?.display_name || modelId;
                const typeColor = obtenirCouleurType(model?.type);
                return (
                  <div
                    key={modelId}
                    className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg border-2 font-semibold ${typeColor}`}
                  >
                    <CheckCircle2 className="h-5 w-5 flex-shrink-0" />
                    <span className="text-sm">{displayName}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </Card>
      )}

      {/* Grille des modèles */}
      <Card className="p-6">
        <div className="space-y-4">
          {/* En-tête de l'onglet */}
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold">
              {`Modèles ${libelleTypeModele(activeTab)}`}
            </h3>
            <div className="text-sm text-muted-foreground">
              {currentSelected.length} sélectionné{currentSelected.length > 1 ? "s" : ""} sur {currentModels.length}
            </div>
          </div>

          {/* Cases à cocher des modèles */}
          {currentModels.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {currentModels.map((model) => {
                // Correspondance des couleurs par type (cohérente avec l'onglet consommation)
                const obtenirStylesType = (type?: string) => {
                  switch(type) {
                    case 'text':
                      return 'bg-gray-500/10 text-gray-600 border-gray-500/20 dark:bg-gray-700 dark:text-gray-200 dark:border-gray-600';
                    case 'image':
                      return 'bg-blue-500/10 text-blue-600 border-blue-500/20 dark:bg-blue-950/60 dark:text-blue-200 dark:border-blue-800';
                    case 'video':
                      return 'bg-purple-500/10 text-purple-600 border-purple-500/20 dark:bg-purple-950/60 dark:text-purple-200 dark:border-purple-800';
                    default:
                      return 'bg-gray-500/10 text-gray-600 border-gray-500/20 dark:bg-gray-700 dark:text-gray-200 dark:border-gray-600';
                  }
                };
                return (
                  <div
                    key={model.model_id}
                    className="flex items-start gap-3 p-3 border rounded-lg hover:bg-gray-50 dark:bg-gray-800 dark:border-gray-700 dark:hover:bg-gray-700 transition-colors"
                  >
                    <input
                      type="checkbox"
                      id={model.model_id}
                      checked={currentSelected.includes(model.model_id)}
                      onChange={() =>
                        gererBasculeDuModele(model.model_id, activeTab)
                      }
                      className="mt-1 h-4 w-4 rounded border-gray-300 cursor-pointer"
                    />
                    <label
                      htmlFor={model.model_id}
                      className="flex-1 cursor-pointer"
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <p className="font-semibold text-sm">
                          {model.display_name}
                        </p>
                        <span className={`text-xs font-bold uppercase px-2 py-0.5 rounded-full border ${obtenirStylesType(model.type)}`}>
                          {libelleTypeModele(model.type)}
                        </span>
                      </div>
                      {model.description && (
                        <p className="text-xs text-muted-foreground mt-1">
                          {model.description}
                        </p>
                      )}
                      {model.provider && (
                        <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                          Fournisseur : {model.provider}
                        </p>
                      )}
                    </label>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="text-center py-8 text-muted-foreground">
              Aucun modèle {libelleTypeModele(activeTab)} disponible
            </p>
          )}
        </div>
      </Card>

      {/* Actions */}
      <Card className="p-4">
        <div className="flex gap-3 justify-end">
          <Button
            variant="outline"
            onClick={gererViderOnglet}
            disabled={currentSelected.length === 0 || saving}
          >
            Effacer la sélection
          </Button>
          <Button
            onClick={gererEnregistrementPreferences}
            disabled={saving || !selectedOrgId}
            className="bg-blue-600 hover:bg-blue-700"
          >
            {!selectedOrgId ? (
              <>
                <AlertCircle className="h-4 w-4 mr-2" />
                Sélectionnez d&apos;abord un organisme
              </>
            ) : saving ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Enregistrement...
              </>
            ) : (
              <>
                <Save className="h-4 w-4 mr-2" />
                Enregistrer les préférences
              </>
            )}
          </Button>
        </div>
      </Card>

      {/* Résumé */}
      <Card className="p-4 bg-primary/5 border-primary/20">
        <p className="text-sm">
          <strong>Résumé :</strong> Vous avez alloué{" "}
          <strong>
            {selectedModels.text.length + selectedModels.image.length + selectedModels.video.length}
          </strong>{" "}
          modèles au total (
          <span className="text-primary">{selectedModels.text.length} texte</span>,{" "}
          <span className="text-primary">{selectedModels.image.length} image</span>,{" "}
          <span className="text-primary">{selectedModels.video.length} vidéo</span>
          )
        </p>
      </Card>
    </div>
  );
};

export default ModelAllocationSettings;
