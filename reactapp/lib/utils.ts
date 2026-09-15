import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

/**
 * Convert a datetime-local input value to UTC ISO string for backend.
 *
 * WHY THIS IS NEEDED:
 * The HTML datetime-local input element returns a naive datetime string
 * (e.g., "2026-07-31T11:00") with NO timezone offset.
 *
 * Per HTML spec, this string is interpreted by the browser as LOCAL time.
 * When we pass it directly to the backend, Pydantic's datetime parser defaults
 * to treating naive ISO strings as UTC, causing a mismatch:
 *   - User selects 11:00 CEST (their local time)
 *   - Input gives "2026-07-31T11:00" (no offset)
 *   - Backend receives this and assumes it's UTC, storing as wrong time
 *
 * SOLUTION:
 * This utility converts the local datetime string to UTC before sending:
 *   - new Date(localString) correctly interprets as LOCAL time (per spec)
 *   - .toISOString() converts to UTC with the Z suffix
 *   - Backend receives "2026-07-31T09:00:00Z" (correct UTC time)
 *
 * @param localDatetimeValue - Raw string from datetime-local input (e.g., "2026-07-31T11:00")
 * @returns ISO 8601 UTC string with Z suffix (e.g., "2026-07-31T09:00:00.000Z")
 *
 * @see isoStringToLocalDatetimeInputValue - Inverse operation (UTC→Local)
 */
export function localDatetimeInputToISOString(localDatetimeValue: string): string {
  if (!localDatetimeValue) {
    return ""
  }
  return new Date(localDatetimeValue).toISOString()
}

/**
 * Convert a UTC ISO string (from backend) to local datetime-local input format.
 *
 * SYMMETRIC INVERSE of localDatetimeInputToISOString().
 *
 * WHY THIS IS NEEDED:
 * When pre-filling a datetime-local input with data from the backend (e.g., editing
 * an existing session), we have a UTC ISO string (e.g., "2026-07-31T09:00:00Z").
 *
 * If we just slice this string (toISOString().slice(0, 16)), we get the UTC components
 * displayed as if they were local time — wrong by the browser's timezone offset.
 *
 * SOLUTION:
 * This utility uses LOCAL date getters (getFullYear, getMonth, etc.) to extract
 * the LOCAL time components from the UTC timestamp, then formats for datetime-local:
 *   - new Date("2026-07-31T09:00:00Z") parses as UTC
 *   - .getHours() returns the LOCAL hour (e.g., 11 if browser is CEST = UTC+2)
 *   - Formatted string "2026-07-31T11:00" is correct for datetime-local input
 *
 * @param isoString - UTC ISO 8601 string from backend (e.g., "2026-07-31T09:00:00Z")
 * @returns Local datetime-local format string (e.g., "2026-07-31T11:00")
 *
 * @see localDatetimeInputToISOString - Inverse operation (Local→UTC)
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
 * Check if a session is actually over by comparing its end_time to the current time.
 *
 * This function considers a session "over" if:
 * 1. Its status is explicitly set to 'Terminé', OR
 * 2. The current time is after the session's end_time
 *
 * This ensures proper status display even if the backend hasn't yet updated
 * the status field automatically.
 *
 * @param session - The Session object with end_time and status fields
 * @returns true if the session is over, false otherwise
 */
export function isSessionActuallyOver(session: { end_time: string; status?: string }): boolean {
  if (session.status === 'Terminé') {
    return true
  }
  const now = new Date()
  const endTime = new Date(session.end_time)
  return endTime < now
}
