import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/**
 * Convertit la valeur d'un champ datetime-local en chaîne ISO UTC pour le backend.
 *
 * POURQUOI C'EST NÉCESSAIRE :
 * L'élément HTML datetime-local renvoie une chaîne de date « naïve »
 * (ex. : "2026-07-31T11:00") SANS décalage horaire.
 *
 * Selon la spécification HTML, cette chaîne est interprétée par le navigateur comme une heure LOCALE.
 * Si on la transmet telle quelle au backend, l'analyseur de dates de Pydantic traite par défaut
 * les chaînes ISO naïves comme de l'UTC, ce qui provoque un décalage :
 *   - L'utilisateur sélectionne 11:00 CEST (son heure locale)
 *   - Le champ fournit "2026-07-31T11:00" (sans décalage)
 *   - Le backend reçoit cette valeur, la suppose en UTC et enregistre une heure erronée
 *
 * SOLUTION :
 * Cet utilitaire convertit la chaîne de date locale en UTC avant l'envoi :
 *   - new Date(localString) l'interprète correctement comme une heure LOCALE (selon la spécification)
 *   - .toISOString() la convertit en UTC avec le suffixe Z
 *   - Le backend reçoit "2026-07-31T09:00:00Z" (heure UTC correcte)
 *
 * @param localDatetimeValue - Chaîne brute issue du champ datetime-local (ex. : "2026-07-31T11:00")
 * @returns Chaîne ISO 8601 en UTC avec le suffixe Z (ex. : "2026-07-31T09:00:00.000Z")
 */
export function localDatetimeInputToISOString(localDatetimeValue: string): string {
  if (!localDatetimeValue) {
    return ""
  }
  return new Date(localDatetimeValue).toISOString()
}

/**
 * Vérifie si une session est réellement terminée en comparant son end_time à l'heure actuelle.
 *
 * Cette fonction considère une session comme « terminée » si :
 * 1. Son statut est explicitement 'Terminé', OU
 * 2. L'heure actuelle est postérieure à l'end_time de la session
 *
 * Cela garantit un affichage correct du statut même si le backend n'a pas encore mis à jour
 * automatiquement le champ status.
 *
 * @param session - L'objet Session avec les champs end_time et status
 * @returns true si la session est terminée, false sinon
 */
export function isSessionActuallyOver(session: { end_time: string; status?: string }): boolean {
  if (session.status === 'Terminé') {
    return true
  }
  const now = new Date()
  const endTime = new Date(session.end_time)
  return endTime < now
}
