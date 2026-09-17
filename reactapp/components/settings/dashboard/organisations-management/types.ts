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

export interface OrganisationFormData {
  nom: string;
  adresse: string;
  ville: string;
  code_postal: string;
  contact: string;
  org_code: string;
}
