/**
 * Définitions de types pour la gestion des groupes
 *
 * Référence de l'API backend :
 * - Nommage des champs : organism_id (et NON org_id)
 * - Les ObjectId sont renvoyés sous forme de chaînes
 * - Horodatages : format ISO 8601
 */

/**
 * Représente un groupe du système
 * Un groupe est un ensemble d'utilisateurs au sein d'un organisme
 */
export interface Group {
  id: string; // _id MongoDB sous forme de chaîne
  name: string; // Nom affiché (ex. : « Promo 2026 - Data Science »)
  organism_id: string; // Identifiant de l'organisme (immuable après la création)
  membres: string[]; // Tableau d'identifiants d'utilisateurs (chaînes)
  created_at: string; // Horodatage ISO 8601
  updated_at: string; // Horodatage ISO 8601
}

/**
 * Interface utilisateur pour la gestion des membres
 * Inclut les champs nécessaires au filtrage des listes déroulantes et à l'affichage
 */
export interface User {
  id: string; // _id MongoDB sous forme de chaîne
  email: string;
  firstName: string;
  lastName: string;
  organism_id: string; // Pour le filtrage par organisme
  roles: string[]; // ['SuperAdmin', 'Admin', 'Formateur', 'Formé', etc.]
}

/**
 * Représente un membre de groupe (utilisateur dans le contexte de l'appartenance à un groupe)
 * Inclut les détails nécessaires à l'affichage de la liste des membres avec leurs rôles
 */
export interface GroupMember {
  id: string; // _id MongoDB de l'utilisateur
  email: string;
  name: string; // Nom affiché
  roles: string[]; // Rôles à afficher
}


/**
 * Charge utile pour la création d'un groupe
 */
export interface CreateGroupPayload {
  name: string;
  organism_id: string;
}

/**
 * Charge utile pour la mise à jour d'un groupe existant
 * Remarque : organism_id est immuable (donc absent ici)
 */
export interface UpdateGroupPayload {
  name?: string;
  // membres doit être modifié via les endpoints distincts d'ajout et de retrait de membre
}

/**
 * Forme de la réponse d'erreur de l'API
 */
export interface ApiError {
  error: string;
  message: string;
  status: number;
  request_id?: string;
}

/**
 * Valeurs des champs React Hook Form pour le formulaire de groupe
 */
export interface GroupFormFields {
  name: string;
  organism_id: string;
}
