"use client";

import React, { useEffect, useState, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useQueryClient } from "react-query";
import { Loader2, AlertCircle, CheckCircle2, Save, ChevronDown } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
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

  // State management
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
  const [orgId, setOrgId] = useState<string | null>(null);
  const [organisations, setOrganisations] = useState<Organisme[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [showOrgDropdown, setShowOrgDropdown] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [allowedModels, setAllowedModels] = useState<string[]>([]);
  const [disableWarningVisible, setDisableWarningVisible] = useState(true);
  const [modelConflictWarning, setModelConflictWarning] = useState<string | null>(null);

  // Fetch all models by type
  const fetchModels = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const result = await authFetch<Model[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
        { method: "GET" }
      );

      if (!result.success || !result.data) {
        throw new Error(result.error || "Failed to fetch models");
      }

      // Group models by type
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
      setError(err instanceof Error ? err.message : "Error loading models");
    }
  }, [authFetch]);

  // Fetch all organisations for SuperAdmin
  const fetchOrganisations = useCallback(async () => {
    try {
      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        { method: "GET" }
      );

      if (result.success && result.data) {
        setOrganisations(result.data);
      }
    } catch (err) {
    }
  }, [authFetch]);

  // Fetch current preferences for organization
  const fetchPreferences = useCallback(async (organizationId: string) => {
    try {
      const result = await authFetch<PreferencesResponse>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${organizationId}/preferences`,
        { method: "GET" }
      );

      if (result.success && result.data) {
        setAllowedModels(result.data.allowed_models || []);
      }
    } catch (err) {
      // Don't show error if preferences don't exist yet (first time setup)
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

  // Initialize: fetch models and get organization ID
  useEffect(() => {
    const initializeComponent = async () => {
      try {
        // Get org ID from user context or headers
        const currentOrgId = currentUser?.organism_id || localStorage.getItem("org_id");
        const isSuperAdmin = currentUser?.roles?.includes("SuperAdmin");

        // For SuperAdmin: fetch all organisations
        if (isSuperAdmin) {
          await fetchOrganisations();
          // If SuperAdmin has an org, use it; otherwise set to null for dropdown selection
          if (currentOrgId) {
            setSelectedOrgId(currentOrgId);
            setOrgId(currentOrgId);
            await fetchModels();
            await fetchPreferences(currentOrgId);
          } else {
            // SuperAdmin without org - need to select one from dropdown
            setSelectedOrgId(null);
            setOrgId(null);
            await fetchModels();
            setAllowedModels([]);
          }
        } else {
          // Regular user - use their assigned org
          if (!currentOrgId) {
            setError("Organization ID not found");
            setLoading(false);
            return;
          }

          setOrgId(currentOrgId);
          setSelectedOrgId(currentOrgId);

          await fetchModels();
          await fetchPreferences(currentOrgId);
        }
      } finally {
        setLoading(false);
      }
    };

    initializeComponent();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Handle organization selection
  const handleSelectOrganisation = async (organisationId: string) => {
    try {
      setSelectedOrgId(organisationId);
      setOrgId(organisationId);
      setShowOrgDropdown(false);
      setSearchQuery("");

      // Fetch preferences for selected organisation
      await fetchPreferences(organisationId);
    } catch (err) {
      setError("Failed to load preferences for selected organisation");
    }
  };

  // Handle checkbox toggle
  const handleModelToggle = (modelId: string, type: "text" | "image" | "video") => {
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

  // Save preferences
  const handleSavePreferences = async () => {
    if (!selectedOrgId) {
      setError("Please select an organization first");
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
        throw new Error(result.error || "Failed to save preferences");
      }

      setSuccessMessage("Model allocations saved successfully!");
      queryClient.invalidateQueries(['org-preferences', selectedOrgId]);
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error saving preferences");
    } finally {
      setSaving(false);
    }
  };

  // Clear all selections for current tab
  const handleClearTab = () => {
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
          <p>Loading model allocation settings...</p>
        </div>
      </Card>
    );
  }

  const currentModels = models[activeTab] || [];
  const currentSelected = selectedModels[activeTab] || [];

  return (
    <div className="w-full space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold">Model Allocation</h2>
        <p className="text-sm text-muted-foreground mt-1">
          Select which AI models are available for your organization
        </p>
      </div>

      {/* Organization Selector - SuperAdmin only */}
      {currentUser?.roles?.includes("SuperAdmin") && (
        <Card className="p-4 bg-card border border-border">
          <div className="space-y-3">
            <label className="text-sm font-semibold text-foreground">
              Select Organization
            </label>

            <DropdownMenu open={showOrgDropdown} onOpenChange={setShowOrgDropdown}>
              <DropdownMenuTrigger asChild>
                <button className="w-full px-4 py-2 border rounded-lg text-left bg-background hover:bg-muted flex items-center justify-between">
                  <span className="text-sm">
                    {selectedOrgId
                      ? organisations.find((o) => o._id === selectedOrgId)?.nom ||
                        "Select organization"
                      : "Select organization"}
                  </span>
                  <ChevronDown className={`h-4 w-4 transition-transform ${showOrgDropdown ? 'rotate-180' : ''}`} />
                </button>
              </DropdownMenuTrigger>

              <DropdownMenuContent className="w-[--radix-dropdown-menu-trigger-width] max-h-96 overflow-y-auto p-0">
                {/* Search input */}
                <div className="p-3 border-b sticky top-0 bg-popover">
                  <input
                    type="text"
                    placeholder="Search organizations..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => e.stopPropagation()}
                    className="w-full px-3 py-2 border rounded text-sm bg-background text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                </div>

                {/* Organization list */}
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
                      onClick={() => handleSelectOrganisation(org._id)}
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
                    No organizations found
                  </p>
                )}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </Card>
      )}

      {/* Show message if SuperAdmin has no org and hasn't selected one */}
      {currentUser?.roles?.includes("SuperAdmin") &&
        !selectedOrgId &&
        organisations.length > 0 && (
          <Card className="p-4 border-amber-200 bg-amber-50">
            <div className="flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
              <div>
                <p className="font-semibold text-amber-900">
                  Select an Organization
                </p>
                <p className="text-sm text-amber-800">
                  You are a SuperAdmin. Select an organization from the dropdown
                  above to allocate models to it.
                </p>
              </div>
            </div>
          </Card>
        )}

      {/* Error Message */}
      {error && (
        <Card className="p-4 border-red-200 bg-red-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-red-900">Error</p>
              <p className="text-sm text-red-800">{error}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Success Message */}
      {successMessage && (
        <Card className="p-4 border-green-200 bg-green-50">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-green-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-green-900">Success</p>
              <p className="text-sm text-green-800">{successMessage}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Model Discontinuation Warning Banner */}
      {disableWarningVisible && (
        <Card className="p-4 border-amber-200 bg-amber-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <p className="font-semibold text-amber-900">
                EdenAI Model Updates
              </p>
              <p className="text-sm text-amber-800 mt-1">
                Some models may become unavailable due to EdenAI provider changes. Check with your administrator if a model allocation fails at runtime. Disabled models cannot be allocated to new sessions.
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

      {/* Session Conflict Warning - Shows if allocating models actively in use */}
      {modelConflictWarning && (
        <Card className="p-4 border-orange-200 bg-orange-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-orange-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-orange-900">
                Active Session Conflict
              </p>
              <p className="text-sm text-orange-800 mt-1">
                {modelConflictWarning}
              </p>
            </div>
          </div>
        </Card>
      )}

      {/* Tab Navigation */}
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
              {tab === "text" ? "Text Models" : tab === "image" ? "Image Models" : "Video Models"}
              <span className="ml-2 text-xs bg-primary/10 text-primary px-2 py-1 rounded">
                {selectedModels[tab].length} / {models[tab].length}
              </span>
            </button>
          ))}
        </div>
      </Card>

      {/* Activated Models Summary - Show on top */}
      {currentSelected.length > 0 && (
        <Card className="p-4 border-primary/20 bg-primary/5">
          <div className="space-y-3">
            <h4 className="font-semibold text-base">
              ✓ Active {activeTab === "text" ? "Text" : activeTab === "image" ? "Image" : "Video"} Models
            </h4>
            <div className="flex flex-wrap gap-3">
              {currentSelected.map((modelId) => {
                // Get model from current tab models, or from all models if not found
                let model = currentModels.find((m) => m.model_id === modelId);
                if (!model) {
                  // Search in all models arrays if not in current tab
                  model = [...models.text, ...models.image, ...models.video].find((m) => m.model_id === modelId);
                }
                // Color mapping by type (matching consumption tab)
                const getTypeColor = (type?: string) => {
                  switch(type) {
                    case 'text':
                      return 'bg-gray-500/15 text-gray-700 border-gray-500/30';
                    case 'image':
                      return 'bg-blue-500/15 text-blue-700 border-blue-500/30';
                    case 'video':
                      return 'bg-purple-500/15 text-purple-700 border-purple-500/30';
                    default:
                      return 'bg-primary/15 text-primary border-primary/30';
                  }
                };
                const displayName = model?.display_name || modelId;
                const typeColor = getTypeColor(model?.type);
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

      {/* Models Grid */}
      <Card className="p-6">
        <div className="space-y-4">
          {/* Tab Header */}
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold">
              {activeTab === "text"
                ? "Text Models"
                : activeTab === "image"
                ? "Image Models"
                : "Video Models"}
            </h3>
            <div className="text-sm text-muted-foreground">
              {currentSelected.length} of {currentModels.length} selected
            </div>
          </div>

          {/* Models Checkboxes */}
          {currentModels.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {currentModels.map((model) => {
                // Color mapping by type (matching consumption tab)
                const getTypeStyles = (type?: string) => {
                  switch(type) {
                    case 'text':
                      return 'bg-gray-500/10 text-gray-600 border-gray-500/20';
                    case 'image':
                      return 'bg-blue-500/10 text-blue-600 border-blue-500/20';
                    case 'video':
                      return 'bg-purple-500/10 text-purple-600 border-purple-500/20';
                    default:
                      return 'bg-gray-500/10 text-gray-600 border-gray-500/20';
                  }
                };
                return (
                  <div
                    key={model.model_id}
                    className="flex items-start gap-3 p-3 border rounded-lg hover:bg-gray-50 transition-colors"
                  >
                    <input
                      type="checkbox"
                      id={model.model_id}
                      checked={currentSelected.includes(model.model_id)}
                      onChange={() =>
                        handleModelToggle(model.model_id, activeTab)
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
                        <span className={`text-xs font-bold uppercase px-2 py-0.5 rounded-full border ${getTypeStyles(model.type)}`}>
                          {model.type}
                        </span>
                      </div>
                      {model.description && (
                        <p className="text-xs text-muted-foreground mt-1">
                          {model.description}
                        </p>
                      )}
                      {model.provider && (
                        <p className="text-xs text-gray-500 mt-1">
                          Provider: {model.provider}
                        </p>
                      )}
                    </label>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="text-center py-8 text-muted-foreground">
              No {activeTab} models available
            </p>
          )}
        </div>
      </Card>

      {/* Actions */}
      <Card className="p-4">
        <div className="flex gap-3 justify-end">
          <Button
            variant="outline"
            onClick={handleClearTab}
            disabled={currentSelected.length === 0 || saving}
          >
            Clear Selection
          </Button>
          <Button
            onClick={handleSavePreferences}
            disabled={saving || !selectedOrgId}
            className="bg-blue-600 hover:bg-blue-700"
          >
            {!selectedOrgId ? (
              <>
                <AlertCircle className="h-4 w-4 mr-2" />
                Select Org First
              </>
            ) : saving ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Saving...
              </>
            ) : (
              <>
                <Save className="h-4 w-4 mr-2" />
                Save Preferences
              </>
            )}
          </Button>
        </div>
      </Card>

      {/* Summary */}
      <Card className="p-4 bg-primary/5 border-primary/20">
        <p className="text-sm">
          <strong>Summary:</strong> You have allocated{" "}
          <strong>
            {selectedModels.text.length + selectedModels.image.length + selectedModels.video.length}
          </strong>{" "}
          models total (
          <span className="text-primary">{selectedModels.text.length} text</span>,{" "}
          <span className="text-primary">{selectedModels.image.length} image</span>,{" "}
          <span className="text-primary">{selectedModels.video.length} video</span>
          )
        </p>
      </Card>
    </div>
  );
};

export default ModelAllocationSettings;
