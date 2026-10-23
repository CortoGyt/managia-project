/**
 * Libellés français affichés pour les rôles.
 *
 * Les clés correspondent aux valeurs de rôle stockées côté backend : elles ne
 * changent pas (elles servent aux contrôles d'accès). Seul l'affichage est
 * traduit, via `libelleRole`.
 */
const LIBELLES_ROLES: Record<string, string> = {
  SuperAdmin: 'Super administrateur',
  Admin: 'Administrateur',
  Formateur: 'Formateur',
  'Formé': 'Formé',
};

/**
 * Renvoie le libellé français d'un rôle.
 * Un rôle inconnu est renvoyé tel quel, pour ne jamais afficher une valeur vide.
 *
 * @param role - Valeur brute du rôle (ex. : 'SuperAdmin')
 * @returns Le libellé à afficher (ex. : 'Super administrateur')
 */
export function libelleRole(role: string): string {
  return LIBELLES_ROLES[role] ?? role;
}

/**
 * Rôles autorisés par page : source unique du menu latéral, de l'accueil et des gardes de page.
 * Une page absente de cette liste est ouverte à tous les rôles.
 */
export const ROLES_PAR_PAGE: Record<string, string[]> = {
  '/sessions': ['SuperAdmin', 'Admin', 'Formateur'],
  '/groups': ['SuperAdmin', 'Admin', 'Formateur'],
  '/users': ['SuperAdmin', 'Admin', 'Formateur'],
  '/organizations': ['SuperAdmin'],
  '/models': ['SuperAdmin', 'Admin'],
  '/budgets': ['SuperAdmin', 'Admin'],
  '/support': ['SuperAdmin', 'Admin', 'Formateur', 'Formé'],
};

/**
 * Indique si l'un des rôles donnés peut ouvrir la page.
 *
 * @param roles - Rôles de l'utilisateur
 * @param href - Chemin de la page (ex. : '/models')
 */
export function peutAcceder(roles: string[] | undefined, href: string): boolean {
  const autorises = ROLES_PAR_PAGE[href];
  return !autorises || !!roles?.some((role) => autorises.includes(role));
}
