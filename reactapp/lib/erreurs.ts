// Message à afficher pour une erreur interceptée dans un catch : son message si c'est une Error qui en a un,
// sinon le texte par défaut fourni (une valeur lancée peut être n'importe quoi, d'où le type unknown).
export function messageErreur(erreur: unknown, parDefaut: string): string {
  return erreur instanceof Error && erreur.message ? erreur.message : parDefaut;
}
