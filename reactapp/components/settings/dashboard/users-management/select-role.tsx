"use client";

import React from "react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { libelleRole } from "@/lib/roles";

interface SelectRoleProps {
  valeur: string;
  onChange: (valeur: string) => void;
  // Admin et SuperAdmin ne sont proposés qu'à un SuperAdmin
  estSuperAdmin: boolean;
}

const SelectRole: React.FC<SelectRoleProps> = ({ valeur, onChange, estSuperAdmin }) => (
  <Select value={valeur} onValueChange={onChange}>
    <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
      <SelectValue />
    </SelectTrigger>
    <SelectContent>
      <SelectItem value="Formé">{libelleRole("Formé")}</SelectItem>
      <SelectItem value="Formateur">{libelleRole("Formateur")}</SelectItem>
      {estSuperAdmin && (
        <>
          <SelectItem value="Admin">{libelleRole("Admin")}</SelectItem>
          <SelectItem value="SuperAdmin">{libelleRole("SuperAdmin")}</SelectItem>
        </>
      )}
    </SelectContent>
  </Select>
);

export default SelectRole;
