"use client";

import React, { useState } from "react";
import { AlertCircle, CheckCircle, Plus, Save, Shield, X } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Admin, AdminAssignmentState, AdminAssignmentMode, OrganisationFormData } from "./types";

function suggestOrgCode(nom: string): string {
  return nom
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-zA-Z]/g, "")
    .toUpperCase()
    .slice(0, 4);
}

interface OrganisationFormCardProps {
  isEditing: boolean;
  formData: OrganisationFormData;
  setFormData: React.Dispatch<React.SetStateAction<OrganisationFormData>>;
  adminAssignment: AdminAssignmentState;
  setAdminAssignment: React.Dispatch<React.SetStateAction<AdminAssignmentState>>;
  eligibleAdmins: Admin[];
  loadingAdmins: boolean;
  onCancel: () => void;
  onSubmit: () => void;
}

const OrganisationFormCard: React.FC<OrganisationFormCardProps> = ({
  isEditing,
  formData,
  setFormData,
  adminAssignment,
  setAdminAssignment,
  eligibleAdmins,
  loadingAdmins,
  onCancel,
  onSubmit,
}) => {
  const [orgCodeManuallyEdited, setOrgCodeManuallyEdited] = useState(false);

  return (
    <Card className="p-8 shadow-lg">
      <h3 className="text-xl font-bold text-slate-900 dark:text-slate-100 mb-6">
        {isEditing ? "Modifier l'organisme" : "Créer un nouvel organisme"}
      </h3>

      <div className="space-y-6">
        <div>
          <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Nom de l&apos;organisme *</label>
          <Input
            type="text"
            value={formData.nom}
            onChange={(e) => {
              const newNom = e.target.value;
              setFormData((prev) => ({
                ...prev,
                nom: newNom,
                org_code: orgCodeManuallyEdited ? prev.org_code : suggestOrgCode(newNom),
              }));
            }}
            placeholder="ex : Tech Academy Paris"
            className="w-full"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Adresse *</label>
          <Input
            type="text"
            value={formData.adresse}
            onChange={(e) => setFormData({ ...formData, adresse: e.target.value })}
            placeholder="ex : 123 Rue de la Paix"
            className="w-full"
            required
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Ville *</label>
            <Input
              type="text"
              value={formData.ville}
              onChange={(e) => setFormData({ ...formData, ville: e.target.value })}
              placeholder="ex : Paris"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Code postal *</label>
            <Input
              type="text"
              value={formData.code_postal}
              onChange={(e) => setFormData({ ...formData, code_postal: e.target.value })}
              placeholder="ex : 75001"
              required
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Email de contact *</label>
          <Input
            type="email"
            value={formData.contact}
            onChange={(e) => setFormData({ ...formData, contact: e.target.value })}
            placeholder="ex : contact@organisation.com"
            className="w-full"
            required
          />
        </div>

        <div>
          <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Code de l&apos;organisme *</label>
          <Input
            type="text"
            value={formData.org_code}
            onChange={(e) => {
              setOrgCodeManuallyEdited(true);
              setFormData({ ...formData, org_code: e.target.value });
            }}
            placeholder="ex : ISEN"
            className="w-full"
            required
          />
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Suggéré automatiquement à partir du nom, modifiable
          </p>
        </div>

        {!isEditing && (
          <div className="space-y-4">
            <div className="border-t border-slate-200 dark:border-slate-700 pt-6" />
            <div className="flex items-center gap-2">
              <Shield className="h-5 w-5 text-blue-600 dark:text-blue-400" />
              <h4 className="font-semibold text-slate-900 dark:text-slate-100">Affectation d&apos;un administrateur (optionnel)</h4>
            </div>

            <div className="space-y-3 bg-slate-50 dark:bg-slate-900/30 p-4 rounded-lg">
              {(["none", "link_existing", "create_new"] as AdminAssignmentMode[]).map((mode) => (
                <label key={mode} className="flex items-center gap-3 cursor-pointer p-2 rounded hover:bg-slate-100 dark:hover:bg-slate-800 transition">
                  <input
                    type="radio"
                    name="admin_mode"
                    value={mode}
                    checked={adminAssignment.mode === mode}
                    onChange={(e) => setAdminAssignment({ mode: e.target.value as AdminAssignmentMode })}
                    className="w-4 h-4"
                  />
                  <span className="text-sm font-medium text-slate-700 dark:text-slate-300">
                    {mode === "none" ? "Aucun administrateur (à affecter plus tard)" : mode === "link_existing" ? "Lier un administrateur existant" : "Créer un nouvel administrateur"}
                  </span>
                </label>
              ))}
            </div>

            {adminAssignment.mode === "link_existing" && (
              <div className="space-y-3 bg-blue-50 dark:bg-blue-950/30 p-4 rounded-lg border border-blue-200 dark:border-blue-800">
                <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300">Sélectionner un administrateur *</label>
                {loadingAdmins ? (
                  <p className="text-sm text-slate-600 dark:text-slate-400">Chargement des administrateurs...</p>
                ) : eligibleAdmins.length > 0 ? (
                  <select
                    value={adminAssignment.admin_user_id || ""}
                    onChange={(e) => setAdminAssignment({ ...adminAssignment, admin_user_id: e.target.value })}
                    className="w-full px-3 py-2 text-sm border border-input rounded-md bg-background text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="">-- Sélectionner un administrateur --</option>
                    {eligibleAdmins.map((admin) => (
                      <option key={admin._id} value={admin._id}>
                        {admin.prenom} {admin.nom} ({admin.email})
                      </option>
                    ))}
                  </select>
                ) : (
                  <p className="text-sm text-orange-600 dark:text-orange-400">Aucun administrateur disponible. Créez-en un ci-dessous à la place.</p>
                )}
              </div>
            )}

            {adminAssignment.mode === "create_new" && (
              <div className="space-y-3 bg-green-50 dark:bg-green-950/30 p-4 rounded-lg border border-green-200 dark:border-green-800">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">Prénom *</label>
                    <Input
                      type="text"
                      value={adminAssignment.prenom || ""}
                      onChange={(e) => setAdminAssignment({ ...adminAssignment, prenom: e.target.value })}
                      placeholder="ex : Jean"
                      className="w-full text-sm"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">Nom *</label>
                    <Input
                      type="text"
                      value={adminAssignment.nom || ""}
                      onChange={(e) => setAdminAssignment({ ...adminAssignment, nom: e.target.value })}
                      placeholder="ex : Dupont"
                      className="w-full text-sm"
                      required
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">Email *</label>
                  <Input
                    type="email"
                    value={adminAssignment.email || ""}
                    onChange={(e) => setAdminAssignment({ ...adminAssignment, email: e.target.value })}
                    placeholder="ex : admin@organisation.com"
                    className="w-full text-sm"
                    required
                  />
                </div>

                <div>
                  <label className="block text-sm font-semibold text-slate-700 dark:text-slate-300 mb-1">Mot de passe (optionnel)</label>
                  <Input
                    type="password"
                    value={adminAssignment.password || ""}
                    onChange={(e) => setAdminAssignment({ ...adminAssignment, password: e.target.value })}
                    placeholder="Laissez vide pour créer un compte en attente et envoyer un lien de réinitialisation"
                    className="w-full text-sm"
                  />
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                    S&apos;il est vide, le compte est créé avec un mot de passe en attente et l&apos;utilisateur le définit via l&apos;email de réinitialisation.
                  </p>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="flex gap-3 justify-end pt-4">
          <Button variant="outline" onClick={onCancel}>
            Annuler
          </Button>
          <Button
            onClick={onSubmit}
            className="bg-blue-600 hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700 text-white"
          >
            <Save className="h-4 w-4 mr-2" />
            {isEditing ? "Mettre à jour" : "Créer"}
          </Button>
        </div>
      </div>
    </Card>
  );
};

export default OrganisationFormCard;
