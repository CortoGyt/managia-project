import React from "react";

export interface Organisme {
  _id: string;
  nom: string;
  ville?: string;
}

export interface Group {
  id: string;
  name: string;
  organism_id?: string;
}

// Formulaire partagé par la création (tous les champs) et l'édition dans le tableau (rôle, statut, groupe à ajouter)
export interface FormulaireUtilisateur {
  email: string;
  nom: string;
  prenom: string;
  roles: string[];
  is_active: boolean;
  organism_id: string;
  group_id: string;
}

export type MajFormulaire = React.Dispatch<React.SetStateAction<FormulaireUtilisateur>>;

export function formulaireVide(): FormulaireUtilisateur {
  return {
    email: "",
    nom: "",
    prenom: "",
    roles: ["Formé"],
    is_active: true,
    organism_id: "",
    group_id: "",
  };
}
