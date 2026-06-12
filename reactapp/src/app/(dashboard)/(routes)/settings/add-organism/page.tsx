"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useRouter } from "next/navigation";
import { Building2, Plus, CheckCircle, AlertCircle } from "lucide-react";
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

const AddOrganismePage: React.FC = () => {
  const { user } = useUser();
  const router = useRouter();
  const authFetch = useAuthFetch();

  // Check authorization
  useEffect(() => {
    if (user && !user.roles.includes("SuperAdmin")) {
      router.push("/dashboard");
    }
  }, [user, router]);

  // State
  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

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
    if (user?.roles.includes("SuperAdmin")) {
      fetchOrganismes();
    }
  }, [user, fetchOrganismes]);

  // Create organisme
  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact) {
      setError("All fields are required");
      return;
    }

    // Simple email validation
    if (!formData.contact.includes("@")) {
      setError("Please enter a valid email address");
      return;
    }

    try {
      setCreating(true);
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

      setSuccessMessage("✓ Organisation created successfully!");
      setFormData({ nom: "", adresse: "", ville: "", code_postal: "", contact: "" });

      setTimeout(() => setSuccessMessage(null), 4000);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error creating organisme");
    } finally {
      setCreating(false);
    }
  };

  // Loading state
  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-muted-foreground">Loading...</p>
      </div>
    );
  }

  // Not superadmin
  if (!user.roles.includes("SuperAdmin")) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Card className="p-8 max-w-md text-center border-red-200 bg-red-50">
          <AlertCircle className="h-12 w-12 text-red-600 mx-auto mb-4" />
          <p className="text-red-900 font-semibold">Access Denied</p>
          <p className="text-sm text-red-800 mt-2">Only SuperAdmins can manage organisations</p>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <div className="flex items-center gap-3 mb-2">
          <Building2 className="h-8 w-8 text-blue-600" />
          <h1 className="text-3xl font-bold text-slate-900">Create Organisation</h1>
        </div>
        <p className="text-slate-600">Add a new organisation to the system</p>
      </div>

      {/* Error Message */}
      {error && (
        <Card className="p-4 border-red-200 bg-red-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 mt-0.5 flex-shrink-0" />
            <p className="text-red-800 text-sm">{error}</p>
          </div>
        </Card>
      )}

      {/* Success Message */}
      {successMessage && (
        <Card className="p-4 border-green-200 bg-green-50">
          <div className="flex items-center gap-3">
            <CheckCircle className="h-5 w-5 text-green-600" />
            <p className="text-green-800 text-sm">{successMessage}</p>
          </div>
        </Card>
      )}

      {/* Form Card */}
      <Card className="p-8 shadow-lg">
        <form onSubmit={handleCreate} className="space-y-6">
          {/* Organisation Name */}
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-2">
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
            <label className="block text-sm font-semibold text-slate-700 mb-2">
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
              <label className="block text-sm font-semibold text-slate-700 mb-2">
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
              <label className="block text-sm font-semibold text-slate-700 mb-2">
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
            <label className="block text-sm font-semibold text-slate-700 mb-2">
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

          {/* Submit Button */}
          <div className="flex justify-end pt-4">
            <Button
              type="submit"
              disabled={creating}
              className="bg-blue-600 hover:bg-blue-700 text-white px-8"
            >
              {creating ? (
                <>
                  <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2" />
                  Creating...
                </>
              ) : (
                <>
                  <Plus className="h-4 w-4 mr-2" />
                  Create Organisation
                </>
              )}
            </Button>
          </div>
        </form>
      </Card>

      {/* Existing Organisations List */}
      <div>
        <h2 className="text-2xl font-bold text-slate-900 mb-4">Existing Organisations</h2>

        {loading ? (
          <Card className="p-8 text-center text-muted-foreground">
            <p>Loading organisations...</p>
          </Card>
        ) : organismes.length > 0 ? (
          <div className="grid gap-4">
            {organismes.map((org) => (
              <Card key={org._id} className="p-4 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-900">{org.nom}</h3>
                    <div className="text-sm text-slate-600 mt-2 space-y-1">
                      <p>📍 {org.adresse}</p>
                      <p>🏙️ {org.ville}, {org.code_postal}</p>
                      <p>📧 {org.contact}</p>
                    </div>
                  </div>
                  <div className="text-xs text-slate-500">
                    {org.created_at && new Date(org.created_at).toLocaleDateString()}
                  </div>
                </div>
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

export default AddOrganismePage;
