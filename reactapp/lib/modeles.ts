/**
 * Libellés français affichés pour les types de modèles IA.
 *
 * Les clés correspondent aux valeurs de type renvoyées par le backend
 * ('text', 'image', 'video') : elles ne changent pas. Seul l'affichage est
 * traduit, via `libelleTypeModele`.
 */
const LIBELLES_TYPES_MODELES: Record<string, string> = {
  text: 'texte',
  image: 'image',
  video: 'vidéo',
};

/**
 * Renvoie le libellé français d'un type de modèle IA.
 * Un type inconnu est renvoyé tel quel, pour ne jamais afficher une valeur vide.
 *
 * @param type - Valeur brute du type (ex. : 'video')
 * @returns Le libellé à afficher (ex. : 'vidéo')
 */
export function libelleTypeModele(type?: string): string {
  if (!type) return '';
  return LIBELLES_TYPES_MODELES[type] ?? type;
}
