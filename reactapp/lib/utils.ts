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
 *
 * @see isoStringToLocalDatetimeInputValue - Opération inverse (UTC → local)
 */
export function localDatetimeInputToISOString(localDatetimeValue: string): string {
  if (!localDatetimeValue) {
    return ""
  }
  return new Date(localDatetimeValue).toISOString()
}

/**
 * Convertit une chaîne ISO UTC (issue du backend) au format d'un champ datetime-local.
 *
 * INVERSE SYMÉTRIQUE de localDatetimeInputToISOString().
 *
 * POURQUOI C'EST NÉCESSAIRE :
 * Lors du pré-remplissage d'un champ datetime-local avec des données du backend (ex. : modification
 * d'une session existante), on dispose d'une chaîne ISO UTC (ex. : "2026-07-31T09:00:00Z").
 *
 * Si l'on se contente de tronquer cette chaîne (toISOString().slice(0, 16)), on obtient les composantes UTC
 * affichées comme si c'étaient des heures locales : c'est faux du décalage horaire du navigateur.
 *
 * SOLUTION :
 * Cet utilitaire utilise les accesseurs de date LOCAUX (getFullYear, getMonth, etc.) pour extraire
 * les composantes de l'heure LOCALE à partir de l'horodatage UTC, puis les formate pour datetime-local :
 *   - new Date("2026-07-31T09:00:00Z") est analysé comme de l'UTC
 *   - .getHours() renvoie l'heure LOCALE (ex. : 11 si le navigateur est en CEST = UTC+2)
 *   - La chaîne formatée "2026-07-31T11:00" est correcte pour un champ datetime-local
 *
 * @param isoString - Chaîne ISO 8601 UTC issue du backend (ex. : "2026-07-31T09:00:00Z")
 * @returns Chaîne au format datetime-local, en heure locale (ex. : "2026-07-31T11:00")
 *
 * @see localDatetimeInputToISOString - Opération inverse (local → UTC)
 */
export function isoStringToLocalDatetimeInputValue(isoString: string): string {
  if (!isoString) return ""
  const date = new Date(isoString)
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return `${year}-${month}-${day}T${hours}:${minutes}`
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
