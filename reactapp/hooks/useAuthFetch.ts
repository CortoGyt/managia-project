/**
 * Hook utilitaire pour les appels d'API, avec logique de nouvelle tentative automatique et gestion des erreurs.
 */

'use client';

import { useCallback } from 'react';
import { useRouter } from 'next/navigation';

interface FetchOptions extends RequestInit {
    maxRetries?: number;
    retryDelay?: number;
    timeout?: number;
}

interface FetchResponse<T> {
    success: boolean;
    data?: T;
    error?: string;
    status?: number;
    headers?: Record<string, string>;
}

/**
 * Hook pour effectuer des appels d'API avec nouvelle tentative, gestion des erreurs et authentification intégrées.
 *
 * ✓ UTILISE DES COOKIES HTTPONLY : le jeton n'est PAS accessible via JavaScript.
 * Envoie automatiquement les cookies avec credentials: 'include'
 *
 * Fonctionnalités :
 * - Prise en charge des cookies HttpOnly (pas de localStorage)
 * - Nouvelle tentative automatique avec attente exponentielle
 * - Gestion correcte des erreurs et journalisation
 * - Redirection vers la connexion en cas d'erreur 401
 * - Réponses typées
 */
export function useAuthFetch() {
    const router = useRouter();

    const fetchWithRetry = useCallback(
        async <T,>(
            url: string,
            options: FetchOptions = {}
        ): Promise<FetchResponse<T>> => {
            const {
                maxRetries = 3,
                retryDelay = 1000,
                timeout = 10000,
                ...fetchOptions
            } = options;

            // Prépare les en-têtes sans jeton (il sera envoyé via le cookie HttpOnly)
            const headers: Record<string, string> = {};

            // Ne définit Content-Type que si le corps n'est pas un FormData
            // Avec un FormData, le navigateur doit définir multipart/form-data automatiquement
            if (!(fetchOptions.body instanceof FormData)) {
                headers['Content-Type'] = 'application/json';
            }

            // Fusionne avec les en-têtes existants s'il y en a
            if (fetchOptions.headers) {
                const existingHeaders = fetchOptions.headers as Record<string, string>;
                Object.assign(headers, existingHeaders);
            }

            let lastError: Error | null = null;

            for (let attempt = 1; attempt <= maxRetries; attempt++) {
                try {
                    // Crée un contrôleur d'annulation pour le délai d'attente
                    const controller = new AbortController();
                    const timeoutId = setTimeout(() => controller.abort(), timeout);

                    const response = await fetch(url, {
                        ...fetchOptions,
                        headers,
                        signal: controller.signal,
                        credentials: 'include'  // ✓ SEND HTTPONLY COOKIES
                    });

                    clearTimeout(timeoutId);

                    // Extrait les en-têtes de la réponse pour les appelants qui en ont besoin
                    // NOTE : le navigateur normalise tous les noms d'en-têtes en minuscules, conformément à la spécification HTTP.
                    // Les appelants doivent lire les en-têtes avec des clés en minuscules : result.headers?.['x-budget-remaining']
                    // et NON result.headers?.['X-Budget-Remaining'] : cette dernière vaudra undefined.
                    const responseHeaders = Object.fromEntries(response.headers.entries());

                    // Gère les erreurs d'authentification
                    if (response.status === 401) {
                        router.push('/sign-in');
                        return {
                            success: false,
                            error: 'Non autorisé',
                            status: 401,
                            headers: responseHeaders
                        };
                    }

                    // Ne relance pas les erreurs 4xx (sauf 429 : trop de requêtes)
                    if (response.status >= 400 && response.status < 500 && response.status !== 429) {
                        const errorData = await response.json().catch(() => ({}));
                        return {
                            success: false,
                            error: errorData.detail || `HTTP ${response.status}`,
                            status: response.status,
                            headers: responseHeaders
                        };
                    }

                    // Succès ou erreur pouvant être relancée
                    if (response.ok) {
                        const data = await response.json();
                        return {
                            success: true,
                            data,
                            status: response.status,
                            headers: responseHeaders
                        };
                    }

                    // Erreurs 5xx ou 429 : nouvelle tentative
                    if (attempt < maxRetries) {
                        const delay = Math.pow(2, attempt - 1) * retryDelay;
                        await new Promise(resolve => setTimeout(resolve, delay));
                        continue;
                    }

                    return {
                        success: false,
                        error: `HTTP ${response.status}`,
                        status: response.status,
                        headers: responseHeaders
                    };

                } catch (error) {
                    lastError = error instanceof Error ? error : new Error(String(error));

                    // Ne relance pas en cas d'annulation (annulé par l'utilisateur ou délai dépassé)
                    if (lastError.name === 'AbortError') {
                        return {
                            success: false,
                            error: "Délai d'attente dépassé"
                        };
                    }

                    // Relance en cas d'erreur réseau
                    if (attempt < maxRetries) {
                        const delay = Math.pow(2, attempt - 1) * retryDelay;
                        await new Promise(resolve => setTimeout(resolve, delay));
                        continue;
                    }

                    return {
                        success: false,
                        error: lastError.message || 'Erreur réseau'
                    };
                }
            }

            return {
                success: false,
                error: lastError?.message || 'Erreur inconnue'
            };
        },
        [router]
    );

    return fetchWithRetry;
}

/**
 * Fonction utilitaire pour des appels d'API ponctuels en dehors d'un composant.
 * Dans les composants React, utilisez plutôt le hook (`useAuthFetch`).
 *
 * ✓ UTILISE DES COOKIES HTTPONLY : le jeton est envoyé automatiquement via des cookies sécurisés
 */
export async function apiFetch<T,>(
    url: string,
    options: FetchOptions = {}
): Promise<FetchResponse<T>> {
    const { maxRetries = 3, retryDelay = 1000, ...fetchOptions } = options;

    // Inutile de récupérer le jeton depuis localStorage : il est dans le cookie HttpOnly et
    // sera envoyé automatiquement dès que credentials: 'include' est défini

    const headers: Record<string, string> = {};

    // Ne définit Content-Type que si le corps n'est pas un FormData
    // Avec un FormData, le navigateur doit définir multipart/form-data automatiquement
    if (!(fetchOptions.body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
    }

    // Fusionne avec les en-têtes existants s'il y en a
    if (fetchOptions.headers) {
        const existingHeaders = fetchOptions.headers as Record<string, string>;
        Object.assign(headers, existingHeaders);
    }

    for (let attempt = 1; attempt <= maxRetries; attempt++) {
        try {
            const response = await fetch(url, {
                ...fetchOptions,
                headers,
                credentials: 'include'  // ✓ SEND HTTPONLY COOKIES
            });

            if (response.ok) {
                const data = await response.json();
                return { success: true, data, status: response.status };
            }

            if (response.status === 401) {
                return {
                    success: false,
                    error: 'Non autorisé',
                    status: 401
                };
            }

            if (response.status >= 500 || response.status === 429) {
                if (attempt < maxRetries) {
                    await new Promise(resolve =>
                        setTimeout(resolve, Math.pow(2, attempt - 1) * retryDelay)
                    );
                    continue;
                }
            }

            const errorData = await response.json().catch(() => ({}));
            return {
                success: false,
                error: errorData.detail || `HTTP ${response.status}`,
                status: response.status
            };
        } catch (error) {
            if (attempt === maxRetries) {
                return {
                    success: false,
                    error: error instanceof Error ? error.message : 'Erreur réseau'
                };
            }
            await new Promise(resolve =>
                setTimeout(resolve, Math.pow(2, attempt - 1) * retryDelay)
            );
        }
    }

    return { success: false, error: 'Erreur inconnue' };
}
