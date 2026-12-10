import { estSessionReellementTerminee } from "@/lib/utils";

type SessionDatee = { start_time: string; end_time: string; status?: string };

/**
 * Ordre du suivi des sessions : les sessions en cours d'abord (la plus récemment commencée en tête),
 * puis les terminées (la plus récemment finie en tête). Renvoie une nouvelle liste.
 */
export function trierSessions<T extends SessionDatee>(sessions: T[]): T[] {
  return [...sessions].sort((a, b) => {
    const aTerminee = estSessionReellementTerminee(a);
    const bTerminee = estSessionReellementTerminee(b);
    if (aTerminee !== bTerminee) return aTerminee ? 1 : -1;
    return aTerminee
      ? Date.parse(b.end_time) - Date.parse(a.end_time)
      : Date.parse(b.start_time) - Date.parse(a.start_time);
  });
}
