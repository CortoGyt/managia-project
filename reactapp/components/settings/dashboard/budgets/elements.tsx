"use client";

import React from "react";
import { AlertCircle, CheckCircle } from "lucide-react";
import { type SituationOrganisme } from "./types";

export const StatutBadge: React.FC<{ ligne: SituationOrganisme }> = ({ ligne }) => {
  if (ligne.depasse) {
    return (
      <span className="rounded px-2 py-0.5 text-xs font-medium bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300">
        Plafond atteint
      </span>
    );
  }
  if (ligne.en_alerte) {
    return (
      <span className="rounded px-2 py-0.5 text-xs font-medium bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300">
        Proche du plafond
      </span>
    );
  }
  return (
    <span className="rounded px-2 py-0.5 text-xs font-medium bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300">
      Normal
    </span>
  );
};

export const ChampTexte: React.FC<{
  id: string;
  libelle: string;
  valeur: string;
  onChange: (valeur: string) => void;
  suffixe: string;
  aide?: string;
  disabled?: boolean;
}> = ({ id, libelle, valeur, onChange, suffixe, aide, disabled }) => (
  <div className="grid gap-1">
    <label htmlFor={id} className="text-sm font-medium">
      {libelle}
    </label>
    <div className="flex items-center gap-2">
      <input
        id={id}
        inputMode="decimal"
        value={valeur}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className="w-36 rounded-md border border-input bg-transparent px-3 py-1.5 text-sm text-foreground disabled:cursor-not-allowed disabled:opacity-50"
      />
      <span className="text-sm text-muted-foreground">{suffixe}</span>
    </div>
    {aide && <p className="text-xs text-muted-foreground">{aide}</p>}
  </div>
);

export const Message: React.FC<{ type: "erreur" | "succes"; texte: string }> = ({ type, texte }) => (
  <div
    className={
      type === "erreur"
        ? "flex items-center gap-2 rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800 dark:border-red-800 dark:bg-red-900/20 dark:text-red-300"
        : "flex items-center gap-2 rounded border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-900/20 dark:text-emerald-300"
    }
  >
    {type === "erreur" ? <AlertCircle className="h-4 w-4" /> : <CheckCircle className="h-4 w-4" />}
    {texte}
  </div>
);
