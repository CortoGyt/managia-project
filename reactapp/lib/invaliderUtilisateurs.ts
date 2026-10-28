import { queryClient } from '@/components/providers/QueryProvider';

// Un utilisateur créé, modifié, supprimé ou importé change les listes d'utilisateurs, les groupes
// et leurs membres : ces trois requêtes sont rechargées au prochain affichage.
export function invaliderUtilisateurs() {
  queryClient.invalidateQueries(['allUsers']);
  queryClient.invalidateQueries('groups');
  queryClient.invalidateQueries('groupMemberIds');
}
