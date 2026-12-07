"use client";

import React from "react";
import { Plus, X } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { User } from "@/types";
import SelectRole from "./select-role";
import RechercheGroupe from "./recherche-groupe";
import { FormulaireUtilisateur, Group, MajFormulaire, Organisme } from "./types";

interface FormulaireCreationProps {
  formData: FormulaireUtilisateur;
  setFormData: MajFormulaire;
  currentUser: User;
  organismes: Organisme[];
  isLoadingOrganismes: boolean;
  groupes: Group[];
  onCreer: () => void;
  onAnnuler: () => void;
}

const FormulaireCreation: React.FC<FormulaireCreationProps> = ({
  formData,
  setFormData,
  currentUser,
  organismes,
  isLoadingOrganismes,
  groupes,
  onCreer,
  onAnnuler,
}) => {
  const estSuperAdmin = currentUser.roles?.includes("SuperAdmin") ?? false;

  return (
    <Card className="p-6 mb-8 bg-blue-50 dark:bg-blue-900/20 border-blue-200">
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold">Créer un nouvel utilisateur</h3>
        <button onClick={onAnnuler} aria-label="Fermer" title="Fermer" className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded">
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div>
          <label className="block text-sm font-medium mb-2">Email</label>
          <Input
            type="email"
            placeholder="user@example.com"
            value={formData.email}
            onChange={(e) => setFormData({ ...formData, email: e.target.value })}
            className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Nom <span className="text-red-500">*</span></label>
          <Input
            type="text"
            placeholder="Nom de famille"
            value={formData.nom}
            onChange={(e) => setFormData({ ...formData, nom: e.target.value })}
            className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Prénom <span className="text-red-500">*</span></label>
          <Input
            type="text"
            placeholder="Prénom"
            value={formData.prenom}
            onChange={(e) => setFormData({ ...formData, prenom: e.target.value })}
            className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Rôle</label>
          <SelectRole
            valeur={formData.roles[0]}
            estSuperAdmin={estSuperAdmin}
            onChange={(value) =>
              setFormData({
                ...formData,
                roles: [value],
                organism_id:
                  value === "SuperAdmin"
                    ? ""
                    : !estSuperAdmin
                      ? currentUser.organism_id || formData.organism_id
                      : formData.organism_id,
                group_id: ["Formateur", "Formé"].includes(value) ? formData.group_id : "",
              })
            }
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-2">Organisme</label>
          {estSuperAdmin ? (
            <Select
              value={formData.organism_id}
              onValueChange={(value) => setFormData({ ...formData, organism_id: value })}
            >
              <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                <SelectValue placeholder={isLoadingOrganismes ? "Chargement des organismes..." : "Sélectionner un organisme"} />
              </SelectTrigger>
              <SelectContent>
                {organismes.map((org) => (
                  <SelectItem key={org._id} value={org._id}>
                    {org.nom}
                    {org.ville ? ` - ${org.ville}` : ""}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : (
            <Input
              value={currentUser.organism_name || currentUser.organism_id || "Aucun organisme disponible"}
              disabled
              className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
            />
          )}
          {estSuperAdmin && !isLoadingOrganismes && organismes.length === 0 && (
            <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">Aucun organisme trouvé. Créez-en un d&apos;abord.</p>
          )}
        </div>

        {["Formateur", "Formé"].includes(formData.roles[0]) && (
          <div className="relative">
            <label className="block text-sm font-medium mb-2">Groupe (optionnel)</label>
            <RechercheGroupe
              variante="creation"
              groupes={groupes}
              groupeChoisi={formData.group_id}
              onChoisir={(groupId) => setFormData({ ...formData, group_id: groupId })}
            />
          </div>
        )}

        <div className="flex items-center gap-2 mt-6">
          <input
            type="checkbox"
            checked={formData.is_active}
            onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
            className="w-4 h-4"
          />
          <label className="text-sm font-medium">Actif</label>
        </div>
      </div>

      <div className="flex gap-2 justify-end">
        <Button variant="outline" onClick={onAnnuler} className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
          Annuler
        </Button>
        <Button onClick={onCreer} className="bg-blue-500 hover:bg-blue-600 text-white">
          <Plus className="w-4 h-4 mr-2" />
          Créer l&apos;utilisateur
        </Button>
      </div>
    </Card>
  );
};

export default FormulaireCreation;
