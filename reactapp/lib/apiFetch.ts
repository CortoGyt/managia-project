/**
 * Appel d'API pour les modules qui ne sont pas des composants React (les services).
 *
 * Reprend les protections de useAuthFetch, qui est un hook et ne peut pas être appelé hors d'un composant :
 * - les cookies HttpOnly sont envoyés (credentials: 'include') ;
 * - l'appel est interrompu après un délai d'attente ;
 * - une réponse 401 (session expirée) renvoie vers la page de connexion.
 *
 * Contrairement à useAuthFetch, la réponse brute est renvoyée (l'appelant lit le JSON et lève ses propres erreurs)
 * et les lectures ne sont pas relancées en cas d'échec.
 */

const DELAI_ATTENTE_MS = 10000;

export async function appelerApi(url: string, options: RequestInit = {}): Promise<Response> {
  const controleur = new AbortController();
  const minuteur = setTimeout(() => controleur.abort(), DELAI_ATTENTE_MS);

  try {
    const reponse = await fetch(url, {
      ...options,
      credentials: 'include',
      signal: controleur.signal,
    });

    if (reponse.status === 401 && typeof window !== 'undefined') {
      window.location.replace('/sign-in');
    }

    return reponse;
  } catch (erreur) {
    if (erreur instanceof Error && erreur.name === 'AbortError') {
      throw new Error("Délai d'attente dépassé");
    }
    throw erreur;
  } finally {
    clearTimeout(minuteur);
  }
}
