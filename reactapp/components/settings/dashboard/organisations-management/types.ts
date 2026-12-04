export interface Admin {
  _id: string;
  email: string;
  prenom: string;
  nom: string;
  is_active: boolean;
  is_primary?: boolean;
  organism_id?: string | null;
}

export interface Organisme {
  _id: string;
  nom: string;
  adresse: string;
  ville: string;
  code_postal: string;
  contact: string;
  org_code: string;
  admin_ids?: string[];
  primary_admin_id?: string;
  created_at?: string;
  // Informations légales (facturation), toutes facultatives
  siren?: string | null;
  siret?: string | null;
  forme_juridique?: string | null;
  tva_intracom?: string | null;
  capital_social_cents?: number | null;
  ville_rcs?: string | null;
  pays?: string | null;
  iban?: string | null;
  bic?: string | null;
  numero_declaration_activite?: string | null;
}

// Informations légales telles que saisies dans le formulaire (texte ; capital en euros)
export interface InfosLegalesFormulaire {
  siren: string;
  siret: string;
  forme_juridique: string;
  tva_intracom: string;
  capital_social: string;
  ville_rcs: string;
  pays: string;
  iban: string;
  bic: string;
  numero_declaration_activite: string;
}

export type AdminAssignmentMode = "none" | "link_existing" | "create_new";

export interface AdminAssignmentState {
  mode: AdminAssignmentMode;
  admin_user_id?: string;
  email?: string;
  password?: string;
  prenom?: string;
  nom?: string;
}

export interface OrganisationFormData extends InfosLegalesFormulaire {
  nom: string;
  adresse: string;
  ville: string;
  code_postal: string;
  contact: string;
  org_code: string;
}
