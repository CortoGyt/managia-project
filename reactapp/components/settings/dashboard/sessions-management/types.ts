// Formulaires de la gestion des sessions : création (tous les champs) et modification (description, dates, statut)
export interface FormulaireCreation {
  session_name: string;
  description: string;
  formateur_id: string;
  group_id: string;
  start_time: string;
  end_time: string;
}

export interface FormulaireEdition {
  description: string;
  start_time: string;
  end_time: string;
  status: string;
}

export interface Organisation {
  _id: string;
  name: string;
}

export interface OptionModele {
  id: string;
  name: string;
}

export function formulaireCreationVide(): FormulaireCreation {
  return { session_name: "", description: "", formateur_id: "", group_id: "", start_time: "", end_time: "" };
}
