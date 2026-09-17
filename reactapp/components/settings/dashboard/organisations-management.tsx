"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { Building2, Plus, AlertCircle, CheckCircle } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import OrganisationsList from "./organisations-management/organisations-list";
import OrganisationFormCard from "./organisations-management/organisation-form-card";
import SelectedOrganisationAdmins from "./organisations-management/selected-organisation-admins";
import {
  Admin,
  AdminAssignmentState,
  Organisme,
  OrganisationFormData,
} from "./organisations-management/types";

const initialFormData: OrganisationFormData = {
  nom: "",
  adresse: "",
  ville: "",
  code_postal: "",
  contact: "",
  org_code: "",
};

const OrganisationsManagement: React.FC = () => {
  const authFetch = useAuthFetch();

  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formData, setFormData] = useState<OrganisationFormData>(initialFormData);
  const [adminAssignment, setAdminAssignment] = useState<AdminAssignmentState>({ mode: "none" });
  const [eligibleAdmins, setEligibleAdmins] = useState<Admin[]>([]);
  const [loadingAdmins, setLoadingAdmins] = useState(false);
  const [selectedOrgId, setSelectedOrgId] = useState<string>("");
  const [selectedOrgAdmins, setSelectedOrgAdmins] = useState<Admin[]>([]);
  const [loadingSelectedOrgAdmins, setLoadingSelectedOrgAdmins] = useState(false);

  const fetchOrganismes = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const result = await authFetch<Organisme[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`, {
        method: "GET",
      });

      if (!result.success || !result.data) {
        throw new Error(result.error || "Failed to fetch organismes");
      }

      const organisations = result.data || [];
      setOrganismes(organisations);
      setSelectedOrgId((previous) => previous || organisations[0]?._id || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error loading organismes");
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  const fetchSelectedOrgAdmins = useCallback(async (orgId: string) => {
    if (!orgId) {
      setSelectedOrgAdmins([]);
      return;
    }

    try {
      setLoadingSelectedOrgAdmins(true);
      const result = await authFetch<Admin[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${orgId}/admins`, {
        method: "GET",
      });

      setSelectedOrgAdmins(result.success && result.data ? result.data : []);
    } catch (err) {
      setSelectedOrgAdmins([]);
    } finally {
      setLoadingSelectedOrgAdmins(false);
    }
  }, [authFetch]);

  const fetchEligibleAdmins = useCallback(async () => {
    try {
      setLoadingAdmins(true);
      const result = await authFetch<Admin[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/admin-candidates`, {
        method: "GET",
      });

      if (!result.success || !result.data) {
        throw new Error(result.error || "Failed to fetch admins");
      }

      setEligibleAdmins(result.data);
    } catch (err) {
      setEligibleAdmins([]);
    } finally {
      setLoadingAdmins(false);
    }
  }, [authFetch]);

  useEffect(() => {
    fetchOrganismes();
    fetchEligibleAdmins();
  }, [fetchOrganismes, fetchEligibleAdmins]);

  useEffect(() => {
    if (isCreating && adminAssignment.mode === "link_existing") {
      fetchEligibleAdmins();
    }
  }, [isCreating, adminAssignment.mode, fetchEligibleAdmins]);

  useEffect(() => {
    if (selectedOrgId) {
      fetchSelectedOrgAdmins(selectedOrgId);
    } else {
      setSelectedOrgAdmins([]);
    }
  }, [selectedOrgId, fetchSelectedOrgAdmins]);

  const handleCreate = async () => {
    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact || !formData.org_code) {
      setError("All fields are required");
      return;
    }

    if (adminAssignment.mode === "link_existing" && !adminAssignment.admin_user_id) {
      setError("Please select an admin to assign");
      return;
    }

    if (adminAssignment.mode === "create_new") {
      if (!adminAssignment.email || !adminAssignment.prenom || !adminAssignment.nom) {
        setError("First name, last name, and email are required for admin creation");
        return;
      }
      if (adminAssignment.password && adminAssignment.password.length < 8) {
        setError("If provided, password must be at least 8 characters");
        return;
      }
    }

    try {
      setError(null);

      const payload: Record<string, unknown> = {
        ...formData,
        admin_assignment:
          adminAssignment.mode === "none"
            ? { mode: "none" }
            : adminAssignment.mode === "link_existing"
              ? { mode: "link_existing", admin_user_id: adminAssignment.admin_user_id }
              : {
                  mode: "create_new",
                  email: adminAssignment.email,
                  password: adminAssignment.password,
                  prenom: adminAssignment.prenom,
                  nom: adminAssignment.nom,
                },
      };

      const result = await authFetch<Organisme>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`, {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (!result.success) {
        throw new Error(result.error || "Failed to create organisme");
      }

      setSuccessMessage(
        "Organisme created successfully!" + (adminAssignment.mode !== "none" ? " Admin assigned." : "")
      );
      setTimeout(() => setSuccessMessage(null), 3000);

      // Automatically select the newly created organisme
      if (result.data?._id) {
        setSelectedOrgId(result.data._id);
      }

      setFormData(initialFormData);
      setAdminAssignment({ mode: "none" });
      setIsCreating(false);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error creating organisme");
    }
  };

  const handleUpdate = async (org: Organisme) => {
    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact) {
      setError("All fields are required");
      return;
    }

    try {
      setError(null);
      const result = await authFetch<Organisme>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${org._id}`, {
        method: "PUT",
        body: JSON.stringify(formData),
      });

      if (!result.success) {
        throw new Error(result.error || "Failed to update organisme");
      }

      setSuccessMessage("Organisme updated successfully!");
      setTimeout(() => setSuccessMessage(null), 3000);
      setFormData(initialFormData);
      setEditingId(null);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error updating organisme");
    }
  };

  const handleDelete = async (orgId: string) => {
    if (!confirm("Are you sure you want to delete this organisme?")) return;

    try {
      setError(null);
      const result = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${orgId}`, { method: "DELETE" });

      if (!result.success) {
        throw new Error(result.error || "Failed to delete organisme");
      }

      setSuccessMessage("Organisme deleted successfully!");
      setTimeout(() => setSuccessMessage(null), 3000);
      if (selectedOrgId === orgId) {
        setSelectedOrgId("");
      }
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Error deleting organisme");
    }
  };

  const startEdit = (org: Organisme) => {
    setFormData({
      nom: org.nom,
      adresse: org.adresse,
      ville: org.ville,
      code_postal: org.code_postal,
      contact: org.contact,
      org_code: org.org_code,
    });
    setEditingId(org._id);
    setSelectedOrgId(org._id);
    setIsCreating(false);
  };

  const handleCancel = () => {
    setFormData(initialFormData);
    setAdminAssignment({ mode: "none" });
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

  const currentEditingOrg = editingId ? organismes.find((org) => org._id === editingId) || null : null;

  return (
    <div className="space-y-8 w-full">
      <div>
        <div className="flex items-center gap-3 mb-2">
          <Building2 className="h-8 w-8 text-blue-600 dark:text-blue-400" />
          <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">Gestion des Organismes</h1>
        </div>
        <p className="text-slate-600 dark:text-slate-400">Create, update, and manage your organizations</p>
      </div>

      {error && (
        <Card className="p-4 border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 dark:text-red-400 mt-0.5 flex-shrink-0" />
            <p className="text-red-800 dark:text-red-200 text-sm">{error}</p>
          </div>
        </Card>
      )}

      {successMessage && (
        <Card className="p-4 border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-950">
          <div className="flex items-center gap-3">
            <CheckCircle className="h-5 w-5 text-green-600 dark:text-green-400" />
            <p className="text-green-800 dark:text-green-200 text-sm">{successMessage}</p>
          </div>
        </Card>
      )}

      <SelectedOrganisationAdmins
        organismes={organismes}
        selectedOrgId={selectedOrgId}
        onSelectedOrgIdChange={setSelectedOrgId}
        selectedOrgAdmins={selectedOrgAdmins}
        loadingSelectedOrgAdmins={loadingSelectedOrgAdmins}
        eligibleAdmins={eligibleAdmins}
        onAdminLinked={() => fetchSelectedOrgAdmins(selectedOrgId)}
      />

      {(isCreating || editingId) && (
        <OrganisationFormCard
          isEditing={Boolean(editingId)}
          formData={formData}
          setFormData={setFormData}
          adminAssignment={adminAssignment}
          setAdminAssignment={setAdminAssignment}
          eligibleAdmins={eligibleAdmins}
          loadingAdmins={loadingAdmins}
          onCancel={handleCancel}
          onSubmit={() => (editingId && currentEditingOrg ? handleUpdate(currentEditingOrg) : handleCreate())}
        />
      )}

      {!isCreating && !editingId && (
        <Button onClick={() => setIsCreating(true)} className="bg-blue-600 hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700 text-white">
          <Plus className="h-4 w-4 mr-2" />
          Add New Organisation
        </Button>
      )}

      <div>
        <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100 mb-4">Existing Organisations</h2>
        <OrganisationsList organismes={organismes} onEdit={startEdit} onDelete={handleDelete} />
      </div>
    </div>
  );
};

export default OrganisationsManagement;
