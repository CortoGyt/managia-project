/** Types et adresse de l'API partagés par la page Budgets. */

export const API = process.env.NEXT_PUBLIC_API_BASE_URL;

export interface ReglagesGlobaux {
  taux_usd_eur_micros: number;
  marge_bp: number;
  plafond_organisme_centimes: number;
  plafond_utilisateur_centimes: number;
}

export interface Surcharges {
  marge_bp?: number;
  plafond_organisme_centimes?: number;
  plafond_utilisateur_centimes?: number;
}

export interface SituationOrganisme {
  mois: string;
  consomme_centimes: number;
  reserve_centimes: number;
  engage_centimes: number;
  plafond_centimes: number;
  plafond_utilisateur_centimes: number;
  marge_bp: number;
  lignes_sans_cout: number;
  depasse: boolean;
  en_alerte: boolean;
  surcharges: Surcharges;
}

export interface LigneOrganisme extends SituationOrganisme {
  organism_id: string;
  nom: string;
}

export type ChampSurchargeable = keyof Surcharges;
