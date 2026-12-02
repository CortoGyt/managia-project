"use client";

import React, { useState } from "react";
import { Shield } from "lucide-react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import { Card } from "@/components/ui/Card";
import { Admin, Organisme } from "./types";

interface SelectedOrganisationAdminsProps {
  organismes: Organisme[];
  selectedOrgId: string;
  onSelectedOrgIdChange: (orgId: string) => void;
  selectedOrgAdmins: Admin[];
  loadingSelectedOrgAdmins: boolean;
  eligibleAdmins: Admin[];
  onAdminsModifies: () => void;
}

const SelectedOrganisationAdmins: React.FC<SelectedOrganisationAdminsProps> = ({
  organismes,
  selectedOrgId,
  onSelectedOrgIdChange,
  selectedOrgAdmins,
  loadingSelectedOrgAdmins,
  eligibleAdmins,
  onAdminsModifies,
}) => {
  const authFetch = useAuthFetch();
  const [selectedCandidateId, setSelectedCandidateId] = useState<string>("");

  const gererAjoutAdmin = async () => {
    if (!selectedCandidateId || !selectedOrgId) return;
    try {
      const result = await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${selectedOrgId}/admins?admin_user_id=${selectedCandidateId}`,
        { method: "POST" }
      );
      if (result.success) {
        setSelectedCandidateId("");
        invaliderUtilisateurs();
        onAdminsModifies();
      }
    } catch (err) {
      console.error("Erreur lors de l'ajout de l'administrateur :", err);
    }
  };

  const gererRetraitAdmin = async (admin: Admin) => {
    const nomAffiche = `${admin.prenom || ""} ${admin.nom || ""}`.trim() || admin.email;
    if (!window.confirm(`Retirer ${nomAffiche} des administrateurs de cet organisme ? Il perdra ses droits sur cet organisme.`)) {
      return;
    }
    const result = await authFetch(
      `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${selectedOrgId}/admins/${admin._id}`,
      { method: "DELETE" }
    );
    if (!result.success) {
      alert(`Erreur : ${result.error}`);
      return;
    }
    invaliderUtilisateurs();
    onAdminsModifies();
  };

  const gererDefinitionPrincipal = async (admin: Admin) => {
    const result = await authFetch(
      `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${selectedOrgId}/admins/${admin._id}/transfer-primary`,
      { method: "POST" }
    );
    if (!result.success) {
      alert(`Erreur : ${result.error}`);
      return;
    }
    onAdminsModifies();
  };

  const availableCandidates = eligibleAdmins.filter((admin) => !admin.organism_id);

  const selectedOrg = organismes.find((org) => org._id === selectedOrgId) || null;

  return (
    <Card className="p-6 shadow-lg border-slate-200 dark:border-slate-800">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between mb-5">
        <div>
          <h3 className="text-xl font-bold text-slate-900 dark:text-slate-100">Administrateurs de l&apos;organisme</h3>
          <p className="text-sm text-slate-600 dark:text-slate-400">Sélectionnez un organisme pour afficher ses administrateurs liés ci-dessous.</p>
        </div>

        <div className="min-w-[280px]">
          <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Organisme sélectionné</label>
          <select
            value={selectedOrgId}
            onChange={(e) => onSelectedOrgIdChange(e.target.value)}
            className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm text-slate-900 dark:text-slate-100 dark:bg-gray-700 dark:border-gray-600"
          >
            <option value="">-- Sélectionner un organisme --</option>
            {organismes.map((org) => (
              <option key={org._id} value={org._id}>
                {org.nom}
                {org.ville ? ` - ${org.ville}` : ""}
              </option>
            ))}
          </select>
        </div>
      </div>

      {selectedOrg ? (
        <div className="space-y-4">
          <div className="rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/30 p-4">
            <div className="flex flex-col gap-2 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <h4 className="text-lg font-semibold text-slate-900 dark:text-slate-100">{selectedOrg.nom}</h4>
                <div className="mt-2 space-y-1 text-sm text-slate-600 dark:text-slate-400">
                  <p>📍 {selectedOrg.adresse}</p>
                  <p>🏙️ {selectedOrg.ville}, {selectedOrg.code_postal}</p>
                  <p>📧 {selectedOrg.contact}</p>
                </div>
              </div>

              <div className="text-xs text-slate-500 dark:text-slate-500">
                {selectedOrg.created_at && <p>Créé le : {new Date(selectedOrg.created_at).toLocaleDateString()}</p>}
                {selectedOrg.admin_ids?.length ? <p className="mt-1">{selectedOrg.admin_ids.length} administrateur{selectedOrg.admin_ids.length > 1 ? "s" : ""} lié{selectedOrg.admin_ids.length > 1 ? "s" : ""}</p> : <p className="mt-1">Aucun administrateur lié pour le moment</p>}
              </div>
            </div>
          </div>

          <div className="overflow-hidden rounded-lg border border-slate-200 dark:border-slate-700">
            <div className="border-b border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-800 px-4 py-3">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                <h4 className="font-semibold text-slate-900 dark:text-slate-100">Administrateurs liés</h4>
              </div>
            </div>

            {loadingSelectedOrgAdmins ? (
              <div className="p-6 text-sm text-slate-600 dark:text-slate-400">Chargement des administrateurs...</div>
            ) : selectedOrgAdmins.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full text-left">
                  <thead className="bg-white dark:bg-slate-900">
                    <tr className="border-b border-slate-200 dark:border-slate-700">
                      <th className="px-4 py-3 text-sm font-semibold text-slate-700 dark:text-slate-300">Nom</th>
                      <th className="px-4 py-3 text-sm font-semibold text-slate-700 dark:text-slate-300">Email</th>
                      <th className="px-4 py-3 text-sm font-semibold text-slate-700 dark:text-slate-300">Statut</th>
                      <th className="px-4 py-3 text-sm font-semibold text-slate-700 dark:text-slate-300">Principal</th>
                      <th className="px-4 py-3 text-sm font-semibold text-slate-700 dark:text-slate-300">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-700 bg-white dark:bg-slate-950">
                    {selectedOrgAdmins.map((admin) => (
                      <tr key={admin._id} className="hover:bg-slate-50 dark:hover:bg-slate-900/60">
                        <td className="px-4 py-3 text-sm text-slate-900 dark:text-slate-100">
                          {admin.prenom || admin.nom ? `${admin.prenom || ""} ${admin.nom || ""}`.trim() : "Administrateur sans nom"}
                        </td>
                        <td className="px-4 py-3 text-sm text-slate-600 dark:text-slate-400">{admin.email}</td>
                        <td className="px-4 py-3 text-sm">
                          {admin.is_active ? (
                            <span className="inline-flex items-center rounded-full bg-green-100 px-2 py-1 text-xs font-medium text-green-700 dark:bg-green-900/40 dark:text-green-300">Actif</span>
                          ) : (
                            <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-1 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">Inactif</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-sm">
                          {admin.is_primary ? (
                            <span className="inline-flex items-center rounded-full bg-blue-100 px-2 py-1 text-xs font-medium text-blue-700 dark:bg-blue-900/40 dark:text-blue-300">Principal</span>
                          ) : (
                            <span className="text-xs text-slate-400">-</span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-sm">
                          <div className="flex gap-2">
                            {!admin.is_primary && (
                              <button
                                onClick={() => gererDefinitionPrincipal(admin)}
                                className="px-3 py-1 text-xs font-medium border border-blue-600 text-blue-600 rounded-md hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors"
                              >
                                Définir principal
                              </button>
                            )}
                            {selectedOrgAdmins.length > 1 && (
                              <button
                                onClick={() => gererRetraitAdmin(admin)}
                                className="px-3 py-1 text-xs font-medium bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors"
                              >
                                Retirer
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="p-6 text-sm text-slate-600 dark:text-slate-400">Aucun administrateur n&apos;est encore lié à cet organisme.</div>
            )}
          </div>

          {/* Section d'ajout d'un administrateur */}
          <div className="rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/30 p-4">
            <h4 className="font-semibold text-slate-900 dark:text-slate-100 mb-3">Ajouter un administrateur</h4>
            {availableCandidates.length > 0 ? (
              <div className="flex items-center gap-2">
                <select
                  value={selectedCandidateId}
                  onChange={(e) => setSelectedCandidateId(e.target.value)}
                  className="flex-1 rounded-md border border-slate-200 dark:border-slate-700 px-3 py-2 text-sm text-slate-900 dark:text-slate-100 bg-white dark:bg-slate-950"
                >
                  <option value="">-- Sélectionner un administrateur à ajouter --</option>
                  {availableCandidates.map((admin) => (
                    <option key={admin._id} value={admin._id}>
                      {admin.prenom} {admin.nom} ({admin.email})
                    </option>
                  ))}
                </select>
                <button
                  onClick={gererAjoutAdmin}
                  disabled={!selectedCandidateId}
                  className="px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  Ajouter
                </button>
              </div>
            ) : (
              <div className="p-3 bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800 rounded-md text-sm text-amber-700 dark:text-amber-300">
                Aucun compte administrateur non affecté disponible : créez d&apos;abord un nouvel administrateur
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="rounded-lg border border-dashed border-slate-300 dark:border-slate-700 p-6 text-sm text-slate-600 dark:text-slate-400">
          Choisissez un organisme ci-dessus pour consulter ses administrateurs liés.
        </div>
      )}
    </Card>
  );
};

export default SelectedOrganisationAdmins;
