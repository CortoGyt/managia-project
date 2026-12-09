"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import { Building2, Plus, AlertCircle, CheckCircle } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import OrganisationsList from "./organisations-management/organisations-list";
import OrganisationFormCard from "./organisations-management/organisation-form-card";
import SelectedOrganisationAdmins from "./organisations-management/selected-organisation-admins";
import ActivationLinkBox from "./ActivationLinkBox";
import {
  Admin,
  AdminAssignmentState,
  Organisme,
  OrganisationFormData,
} from "./organisations-management/types";
import {
  INFOS_LEGALES_VIDES,
  MESSAGE_INFOS_LEGALES_REFUSEES,
  champsGeneraux,
  infosLegalesDepuisOrganisme,
  infosLegalesPourEnvoi,
  infosLegalesPourModification,
} from "./organisations-management/infos-legales";

const initialFormData: OrganisationFormData = {
  nom: "",
  adresse: "",
  ville: "",
  code_postal: "",
  contact: "",
  org_code: "",
  ...INFOS_LEGALES_VIDES,
};

const OrganisationsManagement: React.FC = () => {
  const authFetch = useAuthFetch();

  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  // Lien d'activation du nouvel admin (renvoyé par l'API uniquement quand l'envoi de mail est désactivé)
  const [activationLink, setActivationLink] = useState<{ email: string; path: string } | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formData, setFormData] = useState<OrganisationFormData>(initialFormData);
  const [adminAssignment, setAdminAssignment] = useState<AdminAssignmentState>({ mode: "none" });
  const [eligibleAdmins, setEligibleAdmins] = useState<Admin[]>([]);
  const [loadingAdmins, setLoadingAdmins] = useState(false);
  const [selectedOrgId, setSelectedOrgId] = useState<string>("");
  const [selectedOrgAdmins, setSelectedOrgAdmins] = useState<Admin[]>([]);
  const [loadingSelectedOrgAdmins, setLoadingSelectedOrgAdmins] = useState(false);

  const recupererOrganismes = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const result = await authFetch<Organisme[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`, {
        method: "GET",
      });

      if (!result.success || !result.data) {
        throw new Error(result.error || "Échec du chargement des organismes");
      }

      const organisations = result.data || [];
      setOrganismes(organisations);
      setSelectedOrgId((previous) => previous || organisations[0]?._id || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors du chargement des organismes");
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  const recupererAdminsOrganismeSelectionne = useCallback(async (orgId: string) => {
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

  const recupererAdminsEligibles = useCallback(async () => {
    try {
      setLoadingAdmins(true);
      const result = await authFetch<Admin[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/admin-candidates`, {
        method: "GET",
      });

      if (!result.success || !result.data) {
        throw new Error(result.error || "Échec du chargement des administrateurs");
      }

      setEligibleAdmins(result.data);
    } catch (err) {
      setEligibleAdmins([]);
    } finally {
      setLoadingAdmins(false);
    }
  }, [authFetch]);

  useEffect(() => {
    recupererOrganismes();
    recupererAdminsEligibles();
  }, [recupererOrganismes, recupererAdminsEligibles]);

  useEffect(() => {
    if (isCreating && adminAssignment.mode === "link_existing") {
      recupererAdminsEligibles();
    }
  }, [isCreating, adminAssignment.mode, recupererAdminsEligibles]);

  useEffect(() => {
    if (selectedOrgId) {
      recupererAdminsOrganismeSelectionne(selectedOrgId);
    } else {
      setSelectedOrgAdmins([]);
    }
  }, [selectedOrgId, recupererAdminsOrganismeSelectionne]);

  const gererCreation = async () => {
    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact || !formData.org_code) {
      setError("Tous les champs sont obligatoires");
      return;
    }

    if (adminAssignment.mode === "link_existing" && !adminAssignment.admin_user_id) {
      setError("Veuillez sélectionner un administrateur à affecter");
      return;
    }

    if (adminAssignment.mode === "create_new") {
      if (!adminAssignment.email || !adminAssignment.prenom || !adminAssignment.nom) {
        setError("Le prénom, le nom et l'email sont obligatoires pour créer un administrateur");
        return;
      }
    }

    const infosLegales = infosLegalesPourEnvoi(formData);
    if (!infosLegales) {
      setError("Capital social invalide : indiquez un montant en euros (ex : 10000)");
      return;
    }

    try {
      setError(null);

      const payload: Record<string, unknown> = {
        ...champsGeneraux(formData),
        ...infosLegales,
        admin_assignment:
          adminAssignment.mode === "none"
            ? { mode: "none" }
            : adminAssignment.mode === "link_existing"
              ? { mode: "link_existing", admin_user_id: adminAssignment.admin_user_id }
              : {
                  mode: "create_new",
                  email: adminAssignment.email,
                  prenom: adminAssignment.prenom,
                  nom: adminAssignment.nom,
                },
      };

      const result = await authFetch<Organisme & { activation_path?: string }>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`, {
        method: "POST",
        body: JSON.stringify(payload),
      });

      if (!result.success) {
        throw new Error(result.status === 422 ? MESSAGE_INFOS_LEGALES_REFUSEES : result.error || "Échec de la création de l'organisme");
      }

      setSuccessMessage(
        "Organisme créé avec succès." + (adminAssignment.mode !== "none" ? " Administrateur affecté." : "")
      );
      setTimeout(() => setSuccessMessage(null), 3000);

      // Envoi de mail désactivé : l'API renvoie le lien d'activation du nouvel admin à transmettre
      const activationPath = result.data?.activation_path;
      if (activationPath && adminAssignment.mode === "create_new" && adminAssignment.email) {
        setActivationLink({ email: adminAssignment.email, path: activationPath });
      }

      // Sélectionne automatiquement l'organisme qui vient d'être créé
      if (result.data?._id) {
        setSelectedOrgId(result.data._id);
      }

      setFormData(initialFormData);
      setAdminAssignment({ mode: "none" });
      setIsCreating(false);
      // Un administrateur a pu être créé ou rattaché à l'organisme
      invaliderUtilisateurs();
      await recupererOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la création de l'organisme");
    }
  };

  const gererMiseAJour = async (org: Organisme) => {
    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact) {
      setError("Tous les champs sont obligatoires");
      return;
    }

    // En modification, un champ légal vidé est envoyé à null pour être effacé
    const infosLegales = infosLegalesPourModification(formData);
    if (!infosLegales) {
      setError("Capital social invalide : indiquez un montant en euros (ex : 10000)");
      return;
    }

    try {
      setError(null);
      const result = await authFetch<Organisme>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${org._id}`, {
        method: "PUT",
        body: JSON.stringify({ ...champsGeneraux(formData), ...infosLegales }),
      });

      if (!result.success) {
        throw new Error(result.status === 422 ? MESSAGE_INFOS_LEGALES_REFUSEES : result.error || "Échec de la mise à jour de l'organisme");
      }

      setSuccessMessage("Organisme mis à jour avec succès.");
      setTimeout(() => setSuccessMessage(null), 3000);
      setFormData(initialFormData);
      setEditingId(null);
      await recupererOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la mise à jour de l'organisme");
    }
  };

  const gererSuppression = async (orgId: string) => {
    if (!confirm("Êtes-vous sûr de vouloir supprimer cet organisme ?")) return;

    try {
      setError(null);
      const result = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${orgId}`, { method: "DELETE" });

      if (!result.success) {
        throw new Error(result.error || "Échec de la suppression de l'organisme");
      }

      setSuccessMessage("Organisme supprimé avec succès.");
      setTimeout(() => setSuccessMessage(null), 3000);
      if (selectedOrgId === orgId) {
        setSelectedOrgId("");
      }
      await recupererOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la suppression de l'organisme");
    }
  };

  const commencerEdition = (org: Organisme) => {
    setFormData({
      nom: org.nom,
      adresse: org.adresse,
      ville: org.ville,
      code_postal: org.code_postal,
      contact: org.contact,
      org_code: org.org_code,
      ...infosLegalesDepuisOrganisme(org),
    });
    setEditingId(org._id);
    setSelectedOrgId(org._id);
    setIsCreating(false);
  };

  const gererAnnulation = () => {
    setFormData(initialFormData);
    setAdminAssignment({ mode: "none" });
    setEditingId(null);
    setIsCreating(false);
    setError(null);
  };

  if (loading) {
    return (
      <Card className="p-8 text-center">
        <p className="text-muted-foreground">Chargement des organismes...</p>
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
        <p className="text-slate-600 dark:text-slate-400">Créez, modifiez et gérez vos organismes</p>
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

      {activationLink && (
        <ActivationLinkBox
          email={activationLink.email}
          path={activationLink.path}
          onClose={() => setActivationLink(null)}
        />
      )}

      <SelectedOrganisationAdmins
        organismes={organismes}
        selectedOrgId={selectedOrgId}
        onSelectedOrgIdChange={setSelectedOrgId}
        selectedOrgAdmins={selectedOrgAdmins}
        loadingSelectedOrgAdmins={loadingSelectedOrgAdmins}
        eligibleAdmins={eligibleAdmins}
        onAdminsModifies={() => {
          recupererAdminsOrganismeSelectionne(selectedOrgId);
          recupererAdminsEligibles();
          recupererOrganismes();
        }}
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
          onCancel={gererAnnulation}
          onSubmit={() => (editingId && currentEditingOrg ? gererMiseAJour(currentEditingOrg) : gererCreation())}
        />
      )}

      {!isCreating && !editingId && (
        <Button onClick={() => setIsCreating(true)} className="bg-blue-600 hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700 text-white">
          <Plus className="h-4 w-4 mr-2" />
          Ajouter un organisme
        </Button>
      )}

      <div>
        <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100 mb-4">Organismes existants</h2>
        <OrganisationsList organismes={organismes} onEdit={commencerEdition} onDelete={gererSuppression} />
      </div>
    </div>
  );
};

export default OrganisationsManagement;
