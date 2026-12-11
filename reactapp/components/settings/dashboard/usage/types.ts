/** Types partagés par la page de consommation. */

export interface FilterState {
    organization?: string;
    group?: string;
    user?: string;
}

export interface OptionFiltre {
    id: string;
    type: "organization" | "group" | "user";
    name: string;
    organism_id?: string;
    group_ids?: string[];
}

export interface ReponseOptions {
    available_filters: OptionFiltre[];
}

export interface LigneUsage {
    id: string;
    type: string | null;
    user_email: string;
    modelused: string;
    detail: string;
    tokens_in: number;
    tokens_out: number;
    total_tokens: number;
    cost: number;
    created_at: string;
}

export interface ResumeModele {
    name: string;
    type: string;
    requestCount: number;
    tokensIn: number;
    tokensOut: number;
    totalTokens: number;
    cost: number;
}

export interface ReponseUsage {
    total_cost: number;
    total_requests: number;
    access_level?: string;
    // Lignes les plus récentes seulement (au plus details_limite) ; totaux et résumé portent sur toute la période
    details: LigneUsage[];
    details_limite: number;
    resume_par_modele: ResumeModele[];
}
