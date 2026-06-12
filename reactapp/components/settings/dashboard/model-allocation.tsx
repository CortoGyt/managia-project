"use client";

import React, { useEffect, useState, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { Loader2, AlertCircle, CheckCircle2, Save } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";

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
  text_models?: string[];
  image_models?: string[];
  video_models?: string[];
  _id?: string;
}

const ModelAllocationSettings: React.FC = () => {
  const { user: currentUser } = useUser();
  const authFetch = useAuthFetch();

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
      console.error("Error fetching models:", err);
    }
  }, [authFetch]);

  // Fetch current preferences for organization
  const fetchPreferences = useCallback(async (organizationId: string) => {
    try {
      const result = await authFetch<PreferencesResponse>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/preferences/${organizationId}`,
        { method: "GET" }
      );

      if (result.success && result.data) {
        setSelectedModels({
          text: result.data.text_models || [],
          image: result.data.image_models || [],
          video: result.data.video_models || [],
        });
      }
    } catch (err) {
      console.error("Error fetching preferences:", err);
      // Don't show error if preferences don't exist yet (first time setup)
      setSelectedModels({
        text: [],
        image: [],
        video: [],
      });
    }
  }, [authFetch]);

  // Initialize: fetch models and get organization ID
  useEffect(() => {
    const initializeComponent = async () => {
      try {
        // Get org ID from user context or headers
        // For now, using a placeholder - will be set from user context
        const currentOrgId = currentUser?.organism_id || localStorage.getItem("org_id");

        if (!currentOrgId) {
          setError("Organization ID not found");
          setLoading(false);
          return;
        }

        setOrgId(currentOrgId);

        // Fetch both models and preferences in parallel
        await Promise.all([
          fetchModels(),
          fetchPreferences(currentOrgId),
        ]);
      } finally {
        setLoading(false);
      }
    };

    initializeComponent();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
    if (!orgId) {
      setError("Organization ID is missing");
      return;
    }

    try {
      setSaving(true);
      setError(null);
      setSuccessMessage(null);

      const result = await authFetch<PreferencesResponse>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/preferences/${orgId}`,
        {
          method: "PUT",
          body: JSON.stringify({
            organism_id: orgId,
            text_models: selectedModels.text,
            image_models: selectedModels.image,
            video_models: selectedModels.video,
          }),
        }
      );

      if (!result.success) {
        throw new Error(result.error || "Failed to save preferences");
      }

      setSuccessMessage("Model allocations saved successfully!");
      setTimeout(() => setSuccessMessage(null), 5000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error saving preferences");
      console.error("Error saving preferences:", err);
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

      {/* Tab Navigation */}
      <Card className="p-4">
        <div className="flex gap-2 border-b">
          {(["text", "image", "video"] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 font-semibold capitalize transition-colors ${
                activeTab === tab
                  ? "border-b-2 border-blue-500 text-blue-600"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {tab === "text" ? "Text Models" : tab === "image" ? "Image Models" : "Video Models"}
              <span className="ml-2 text-xs bg-gray-200 px-2 py-1 rounded">
                {currentModels.length}
              </span>
            </button>
          ))}
        </div>
      </Card>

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
              {currentModels.map((model) => (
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
                    <p className="font-semibold text-sm">
                      {model.display_name}
                    </p>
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
              ))}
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
            disabled={saving}
            className="bg-blue-600 hover:bg-blue-700"
          >
            {saving ? (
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
      <Card className="p-4 bg-blue-50 border-blue-200">
        <p className="text-sm">
          <strong>Summary:</strong> You have allocated{" "}
          <strong>
            {selectedModels.text.length + selectedModels.image.length + selectedModels.video.length}
          </strong>{" "}
          models total (
          <span className="text-blue-600">{selectedModels.text.length} text</span>,{" "}
          <span className="text-blue-600">{selectedModels.image.length} image</span>,{" "}
          <span className="text-blue-600">{selectedModels.video.length} video</span>
          )
        </p>
      </Card>
    </div>
  );
};

export default ModelAllocationSettings;
