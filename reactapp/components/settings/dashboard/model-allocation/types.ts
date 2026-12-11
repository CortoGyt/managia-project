/** Types partagés par la page d'allocation des modèles IA. */

export type TypeModele = "text" | "image" | "video";

export interface Modele {
  model_id: string;
  display_name: string;
  type: TypeModele;
  description?: string;
  provider?: string;
  is_active?: boolean;
}

export type ModelesParType = Record<TypeModele, Modele[]>;

export type SelectionParType = Record<TypeModele, string[]>;

export interface ReponsePreferences {
  organism_id: string;
  allowed_models?: string[];
  _id?: string;
}

export interface Organisme {
  _id: string;
  nom: string;
  adresse?: string;
  ville?: string;
}

export const TYPES_MODELES: readonly TypeModele[] = ["text", "image", "video"];

export function parTypeVide<T>(): Record<TypeModele, T[]> {
  return { text: [], image: [], video: [] };
}
