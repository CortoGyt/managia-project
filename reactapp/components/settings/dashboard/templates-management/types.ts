// Organisme tel que renvoyé par /organismes/ (nom), complété de name pour l'affichage
export interface Organization {
  _id: string;
  name?: string; // issu de nom
  nom?: string;  // champ brut de l'API
}

export interface ModelOption {
  id: string;
  name: string;
  model_type?: string;
}
