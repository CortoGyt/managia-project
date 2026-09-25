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
