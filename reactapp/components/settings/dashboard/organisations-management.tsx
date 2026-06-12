"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { Building2, Plus, Edit2, Trash2, X, CheckCircle, Save } from "lucide-react";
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
      <Card className="p-6">
        <p>Loading organismes...</p>
      </Card>
    );
  }

  return (
    <div className="w-full space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-2xl font-bold flex items-center gap-2">
          <Building2 className="h-6 w-6" />
          Gestion des Organismes
        </h2>
        <p className="text-sm text-muted-foreground mt-1">Create, update, and manage your organizations</p>
      </div>

      {/* Error Message */}
      {error && (
        <Card className="p-4 border-red-200 bg-red-50">
          <p className="text-sm text-red-800">{error}</p>
        </Card>
      )}

      {/* Success Message */}
      {successMessage && (
        <Card className="p-4 border-green-200 bg-green-50">
          <div className="flex items-center gap-2">
            <CheckCircle className="h-5 w-5 text-green-600" />
            <p className="text-sm text-green-800">{successMessage}</p>
          </div>
        </Card>
      )}

      {/* Create/Edit Form */}
      {(isCreating || editingId) && (
        <Card className="p-6 border-blue-200 bg-blue-50">
          <h3 className="text-lg font-semibold mb-4">
            {editingId ? "Edit Organisme" : "Create New Organisme"}
          </h3>

          <div className="space-y-4">
            <div>
              <label className="block text-sm font-semibold mb-1">Name</label>
              <Input
                type="text"
                value={formData.nom}
                onChange={(e) => setFormData({ ...formData, nom: e.target.value })}
                placeholder="Organization name"
              />
            </div>

            <div>
              <label className="block text-sm font-semibold mb-1">Address</label>
              <Input
                type="text"
                value={formData.adresse}
                onChange={(e) => setFormData({ ...formData, adresse: e.target.value })}
                placeholder="Street address"
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-semibold mb-1">City</label>
                <Input
                  type="text"
                  value={formData.ville}
                  onChange={(e) => setFormData({ ...formData, ville: e.target.value })}
                  placeholder="City"
                />
              </div>

              <div>
                <label className="block text-sm font-semibold mb-1">Postal Code</label>
                <Input
                  type="text"
                  value={formData.code_postal}
                  onChange={(e) => setFormData({ ...formData, code_postal: e.target.value })}
                  placeholder="Postal code"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-semibold mb-1">Contact Email</label>
              <Input
                type="email"
                value={formData.contact}
                onChange={(e) => setFormData({ ...formData, contact: e.target.value })}
                placeholder="contact@example.com"
              />
            </div>

            <div className="flex gap-3 justify-end">
              <Button variant="outline" onClick={handleCancel}>
                Cancel
              </Button>
              <Button
                onClick={() => (editingId ? handleUpdate(organismes.find((o) => o._id === editingId)!) : handleCreate())}
                className="bg-blue-600 hover:bg-blue-700"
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
        <Button onClick={() => setIsCreating(true)} className="bg-green-600 hover:bg-green-700">
          <Plus className="h-4 w-4 mr-2" />
          Add New Organisme
        </Button>
      )}

      {/* Organismes List */}
      <div className="space-y-3">
        {organismes.length > 0 ? (
          organismes.map((org) => (
            <Card key={org._id} className="p-4">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <h4 className="font-semibold text-lg">{org.nom}</h4>
                  <div className="text-sm text-muted-foreground mt-2 space-y-1">
                    <p>📍 {org.adresse}</p>
                    <p>🏙️ {org.ville}, {org.code_postal}</p>
                    <p>📧 {org.contact}</p>
                    {org.created_at && <p className="text-xs">Created: {new Date(org.created_at).toLocaleDateString()}</p>}
                  </div>
                </div>

                <div className="flex gap-2">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => startEdit(org)}
                    className="text-blue-600 hover:text-blue-700"
                  >
                    <Edit2 className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete(org._id)}
                    className="text-red-600 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </Card>
          ))
        ) : (
          <Card className="p-8 text-center text-muted-foreground">
            <p>No organismes yet. Create your first one!</p>
          </Card>
        )}
      </div>
    </div>
  );
};

export default OrganisationsManagement;
