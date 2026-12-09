// Formes des réponses de /users/import/process et /users/import/confirm (miroir de app/models/csv_models.py)

// Une ligne de l'aperçu : un formateur (une par groupe) ou un formé
export interface LigneApercu {
  Groupe: string;
  type: "formateur" | "eleve";
  Formateur_NOM?: string;
  "Formateur_Prénom"?: string;
  Formateur_mail?: string;
  Eleve_NOM?: string;
  Eleve_Prenom?: string;
  Eleve_Mail?: string;
  formateur_email_error?: boolean;
  email_error?: boolean;
}

interface GroupeAffecte {
  groupe_name: string;
  eleve_count: number;
}

// Formateur refusé à l'aperçu : introuvable, d'un autre organisme ou sans le rôle Formateur
export interface FormateurRefuse {
  formateur_email: string;
  formateur_nom?: string;
  formateur_prenom?: string;
  affected_groups: GroupeAffecte[];
  total_eleves: number;
  reason?: "not_found" | "wrong_organization" | "not_formateur" | null;
}

interface RapportFormateurs {
  missing_formateurs: FormateurRefuse[];
  total_missing_formateurs: number;
  total_affected_eleves?: number;
  total_affected_groups?: number;
}

export interface ReponseApercu {
  success: boolean;
  count?: number;
  invalid_emails?: number;
  preview: LigneApercu[];
  formateurs_validation?: RapportFormateurs | null;
}

interface ErreurLigneCSV {
  field: string;
  error_message: string;
  row_context?: string | null;
}

export interface ReponseConfirmation {
  success: boolean;
  users?: number;
  groups?: number;
  emails_sent?: number;
  activation_links?: { email: string; nom?: string; prenom?: string; activation_path: string }[];
  // Une ancienne forme de réponse pouvait contenir des chaînes
  errors?: (ErreurLigneCSV | string)[];
  // Ancienne forme de réponse : le détail était imbriqué
  details?: ReponseConfirmation;
}
