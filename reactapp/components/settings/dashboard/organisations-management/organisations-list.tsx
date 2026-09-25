"use client";

import React from "react";
import { Building2, Edit2, Shield, Trash2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Organisme } from "./types";

interface OrganisationsListProps {
  organismes: Organisme[];
  onEdit: (org: Organisme) => void;
  onDelete: (orgId: string) => void;
}

const OrganisationsList: React.FC<OrganisationsListProps> = ({ organismes, onEdit, onDelete }) => {
  if (organismes.length === 0) {
    return (
      <Card className="p-8 text-center text-muted-foreground">
        <p>Aucun organisme pour le moment. Créez le premier ci-dessus !</p>
      </Card>
    );
  }

  return (
    <div className="grid gap-4">
      {organismes.map((org) => (
        <Card key={org._id} className="p-4 hover:shadow-md dark:hover:shadow-lg transition-shadow">
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <div className="flex items-center gap-2">
                <Building2 className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                <h3 className="font-semibold text-slate-900 dark:text-slate-100">{org.nom}</h3>
              </div>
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
                onClick={() => onEdit(org)}
                className="text-blue-600 dark:text-blue-400 hover:text-blue-700 dark:hover:text-blue-300"
              >
                <Edit2 className="h-4 w-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onDelete(org._id)}
                className="text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          </div>

          {org.admin_ids && org.admin_ids.length > 0 && (
            <div className="mt-3 pt-3 border-t border-slate-200 dark:border-slate-700">
              <div className="flex items-center gap-2 mb-2">
                <Shield className="h-4 w-4 text-blue-600 dark:text-blue-400" />
                <span className="text-xs font-semibold text-slate-600 dark:text-slate-400">
                  {org.admin_ids.length} administrateur{org.admin_ids.length !== 1 ? "s" : ""}
                </span>
              </div>
              {org.primary_admin_id && (
                <p className="text-xs text-blue-600 dark:text-blue-400">
                  Principal : <span className="font-medium">{org.primary_admin_id}</span>
                </p>
              )}
            </div>
          )}

          {org.created_at && (
            <div className="text-xs text-slate-500 dark:text-slate-500 mt-3">
              Créé le : {new Date(org.created_at).toLocaleDateString()}
            </div>
          )}
        </Card>
      ))}
    </div>
  );
};

export default OrganisationsList;
