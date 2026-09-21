/**
 * Libellés français affichés pour les types de templates de session.
 *
 * Les clés correspondent aux valeurs de `template_type` renvoyées par le backend
 * ('video_course', 'text_course', 'image_course') : elles ne changent pas.
 * Seul l'affichage est traduit, via `libelleTypeTemplate`.
 */
const LIBELLES_TYPES_TEMPLATES: Record<string, string> = {
  video_course: 'Cours Vidéo',
  text_course: 'Cours Texte',
  image_course: 'Cours Image',
};

/**
 * Renvoie le libellé français d'un type de template de session.
 * Un type inconnu est renvoyé tel quel, pour ne jamais afficher une valeur vide.
 *
 * @param type - Valeur brute du type (ex. : 'video_course')
 * @returns Le libellé à afficher (ex. : 'Cours Vidéo')
 */
export function libelleTypeTemplate(type?: string): string {
  if (!type) return '';
  return LIBELLES_TYPES_TEMPLATES[type] ?? type;
}
