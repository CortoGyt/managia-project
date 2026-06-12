"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { Building2, Plus, Edit2, Trash2, X, CheckCircle, AlertCircle, Save } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Organisme {
  _id: string;
  nom: string;
  adresse: string;
  ville: string;
  code_postal: string;
  contact: string;
  created_at?: string;
}

const OrganisationsManagement: React.FC = () => {
  const authFetch = useAuthFetch();

  // State
  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const [isCreating, setIsCreating] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const [formData, setFormData] = useState({
    nom: "",
    adresse: "",
    ville: "",
    code_postal: "",
    contact: "",
  });

  // Fetch organismes
  const fetchOrganismes = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        { method: "GET" }
      );

      if (!result.success || !result.data) {
        throw new Error(result.error || "Failed to fetch organismes");
      }

      setOrganismes(result.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error loading organismes");
      console.error("Error fetching organismes:", err);
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    fetchOrganismes();
  }, [fetchOrganismes]);

  // Create organisme
  const handleCreate = async () => {
    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact) {
      setError("All fields are required");
      return;
    }

    try {
      setError(null);
      const result = await authFetch<Organisme>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        {
          method: "POST",
          body: JSON.stringify(formData),
        }
      );

      if (!result.success) {
        throw new Error(result.error || "Failed to create organisme");
      }

      setSuccessMessage("Organisme created successfully!");
      setTimeout(() => setSuccessMessage(null), 3000);
      setFormData({ nom: "", adresse: "", ville: "", code_postal: "", contact: "" });
      setIsCreating(false);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error creating organisme");
    }
  };

  // Update organisme
  const handleUpdate = async (org: Organisme) => {
    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact) {
      setError("All fields are required");
      return;
    }

    try {
      setError(null);
      const result = await authFetch<Organisme>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${org._id}`,
        {
          method: "PUT",
          body: JSON.stringify(formData),
        }
      );

      if (!result.success) {
        throw new Error(result.error || "Failed to update organisme");
      }

      setSuccessMessage("Organisme updated successfully!");
      setTimeout(() => setSuccessMessage(null), 3000);
      setFormData({ nom: "", adresse: "", ville: "", code_postal: "", contact: "" });
      setEditingId(null);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error updating organisme");
    }
  };

  // Delete organisme
  const handleDelete = async (org_id: string) => {
    if (!confirm("Are you sure you want to delete this organisme?")) return;

    try {
      setError(null);
      const result = await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${org_id}`,
        { method: "DELETE" }
      );

      if (!result.success) {
        throw new Error(result.error || "Failed to delete organisme");
      }

      setSuccessMessage("Organisme deleted successfully!");
      setTimeout(() => setSuccessMessage(null), 3000);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error deleting organisme");
    }
  };

  // Edit organisme
  const startEdit = (org: Organisme) => {
    setFormData({
      nom: org.nom,
      adresse: org.adresse,
      ville: org.ville,
      code_postal: org.code_postal,
      contact: org.contact,
    });
    setEditingId(org._id);
    setIsCreating(false);
  };

  // Cancel edit/create
  const handleCancel = () => {
    setFormData({ nom: "", adresse: "", ville: "", code_postal: "", contact: "" });
    setEditingId(null);
    setIsCreating(false);
    setError(null);
  };

  if (loading) {
    return (
      <Card className="p-8 text-center">
        <p className="text-muted-foreground">Loading organisations...</p>
      </Card>
    );
  }

  return (
    <div className="space-y-8 w-full">
      {/* Header */}
      <div>
        <div className="flex items-center gap-3 mb-2">
          <Building2 className="h-8 w-8 text-blue-600 dark:text-blue-400" />
          <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">Gestion des Organismes</h1>
        </div>
        <p className="text-slate-600 dark:text-slate-400">Create, update, and manage your organizations</p>
      </div>

      {/* Error Message */}
      {error && (
        <Card className="p-4 border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 dark:text-red-400 mt-0.5 flex-shrink-0" />
            <p className="text-red-800 dark:text-red-200 text-sm">{error}</p>
          </div>
        </Card>
      )}

      {/* Success Message */}
      {successMessage && (
        <Card className="p-4 border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-950">
          <div className="flex items-center gap-3">
            <CheckCircle className="h-5 w-5 text-green-600 dark:text-green-400" />
            <p className="text-green-800 dark:text-green-200 text-sm">{successMessage}</p>
          </div>
        </Card>
      )}

      {/* Form Card */}
      {(isCreating || editingId) && (
        <Card className="p-8 shadow-lg">
          <h3 className="text-xl font-bold text-slate-900 dark:text-slate-100 mb-6">
            {editingId ? "Edit Organisation" : "Create New Organisation"}
          </h3>

          <div className="space-y-6">
            {/* Organisation Name */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">
                Organisation Name *
              </label>
              <Input
                type="text"
                value={formData.nom}
                onChange={(e) => setFormData({ ...formData, nom: e.target.value })}
                placeholder="e.g., Tech Academy Paris"
                className="w-full"
                required
              />
            </div>

            {/* Address */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">
                Address *
              </label>
              <Input
                type="text"
                value={formData.adresse}
                onChange={(e) => setFormData({ ...formData, adresse: e.target.value })}
                placeholder="e.g., 123 Rue de la Paix"
                className="w-full"
                required
              />
            </div>

            {/* City & Postal Code */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">
                  City *
                </label>
                <Input
                  type="text"
                  value={formData.ville}
                  onChange={(e) => setFormData({ ...formData, ville: e.target.value })}
                  placeholder="e.g., Paris"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">
                  Postal Code *
                </label>
                <Input
                  type="text"
                  value={formData.code_postal}
                  onChange={(e) => setFormData({ ...formData, code_postal: e.target.value })}
                  placeholder="e.g., 75001"
                  required
                />
              </div>
            </div>

            {/* Contact Email */}
            <div>
              <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">
                Contact Email *
              </label>
              <Input
                type="email"
                value={formData.contact}
                onChange={(e) => setFormData({ ...formData, contact: e.target.value })}
                placeholder="e.g., contact@organisation.com"
                className="w-full"
                required
              />
            </div>

            {/* Action Buttons */}
            <div className="flex gap-3 justify-end pt-4">
              <Button variant="outline" onClick={handleCancel}>
                Cancel
              </Button>
              <Button
                onClick={() => (editingId ? handleUpdate(organismes.find((o) => o._id === editingId)!) : handleCreate())}
                className="bg-blue-600 hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700 text-white"
              >
                <Save className="h-4 w-4 mr-2" />
                {editingId ? "Update" : "Create"}
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Create Button */}
      {!isCreating && !editingId && (
        <Button onClick={() => setIsCreating(true)} className="bg-blue-600 hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700 text-white">
          <Plus className="h-4 w-4 mr-2" />
          Add New Organisation
        </Button>
      )}

      {/* Existing Organisations */}
      <div>
        <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100 mb-4">Existing Organisations</h2>

        {organismes.length > 0 ? (
          <div className="grid gap-4">
            {organismes.map((org) => (
              <Card key={org._id} className="p-4 hover:shadow-md dark:hover:shadow-lg transition-shadow">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <h3 className="font-semibold text-slate-900 dark:text-slate-100">{org.nom}</h3>
                    <div className="text-sm text-slate-600 dark:text-slate-400 mt-2 space-y-1">
                      <p>📍 {org.adresse}</p>
                      <p>🏙️ {org.ville}, {org.code_postal}</p>
                      <p>📧 {org.contact}</p>
                    </div>
                  </div>
                  <div className="flex gap-2 flex-shrink-0">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => startEdit(org)}
                      className="text-blue-600 dark:text-blue-400 hover:text-blue-700 dark:hover:text-blue-300"
                    >
                      <Edit2 className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleDelete(org._id)}
                      className="text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
                {org.created_at && (
                  <div className="text-xs text-slate-500 dark:text-slate-500 mt-3">
                    Created: {new Date(org.created_at).toLocaleDateString()}
                  </div>
                )}
              </Card>
            ))}
          </div>
        ) : (
          <Card className="p-8 text-center text-muted-foreground">
            <p>No organisations yet. Create your first one above!</p>
          </Card>
        )}
      </div>
    </div>
  );
};

export default OrganisationsManagement;
