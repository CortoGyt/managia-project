// Formes des réponses de l'API utilisées par plusieurs pages (miroir du back)

// Modèle IA de /models/active et /models/active/{type} (services/model_service.py::_transformer)
export interface ModeleActif {
  id?: string;
  model_id: string;
  display_name?: string;
  name?: string;
  type?: string;
  provider?: string;
}

// Organisme de /organismes/ (le nom est dans « nom » ; certains écrans ajoutent « name » pour l'affichage)
export interface OrganismeApi {
  _id: string;
  id?: string;
  nom?: string;
  name?: string;
  ville?: string;
}

// Compte de /users/management/formaturs (nom de route historique)
export interface FormateurApi {
  id: string;
  email?: string;
  nom?: string;
  prenom?: string;
  matricule?: string;
}

// Réponse de /prompts/create_prompt
export interface ReponsePrompt {
  id?: string;
  generated_response?: string;
  modelused?: string;
}

// Élément d'historique de /prompts/list_prompt_user, /prompts/list_comparisons_user et /prompts/list_prompts_page
// (created_at peut arriver au format étendu de MongoDB { $date: ... })
export interface ElementHistorique {
  id?: string;
  type?: string;
  user_prompt: string;
  generated_response?: string;
  modelused?: string;
  image?: string;
  created_at?: string | { $date: string };
  responses?: { model_id: string; generated_response: string }[];
}

// Réponse de /prompts/compare
export interface ReponseComparaison {
  id?: string;
  responses?: { model_id: string; generated_response: string }[];
}
