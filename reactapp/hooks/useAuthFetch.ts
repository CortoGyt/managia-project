/**
 * Utility hook for API calls with automatic retry logic and error handling.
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
 * Hook for making API calls with built-in retry logic, error handling, and auth.
 *
 * ✓ USES HTTPONLY COOKIES: Token is NOT accessed via JavaScript.
 * Automatically sends cookies with credentials: 'include'
 *
 * Features:
 * - HttpOnly cookie support (no localStorage)
 * - Automatic retry with exponential backoff
 * - Proper error handling and logging
 * - Redirect to login on 401
 * - Type-safe responses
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

            // Setup headers without token (it will be sent via HttpOnly cookie)
            const headers: Record<string, string> = {};

            // Only set Content-Type if body is not FormData
            // FormData should let the browser set multipart/form-data automatically
            if (!(fetchOptions.body instanceof FormData)) {
                headers['Content-Type'] = 'application/json';
            }

            // Merge with existing headers if provided
            if (fetchOptions.headers) {
                const existingHeaders = fetchOptions.headers as Record<string, string>;
                Object.assign(headers, existingHeaders);
            }

            let lastError: Error | null = null;

            for (let attempt = 1; attempt <= maxRetries; attempt++) {
                try {
                    // Create abort controller for timeout
                    const controller = new AbortController();
                    const timeoutId = setTimeout(() => controller.abort(), timeout);

                    const response = await fetch(url, {
                        ...fetchOptions,
                        headers,
                        signal: controller.signal,
                        credentials: 'include'  // ✓ SEND HTTPONLY COOKIES
                    });

                    clearTimeout(timeoutId);

                    // Extract response headers for callers who need them
                    // NOTE: Browser normalizes all header names to lowercase per HTTP spec.
                    // Callers must read headers using lowercase keys: result.headers?.['x-budget-remaining']
                    // NOT result.headers?.['X-Budget-Remaining'] — the latter will be undefined.
                    const responseHeaders = Object.fromEntries(response.headers.entries());

                    // Handle authentication errors
                    if (response.status === 401) {
                        router.push('/sign-in');
                        return {
                            success: false,
                            error: 'Unauthorized',
                            status: 401,
                            headers: responseHeaders
                        };
                    }

                    // Don't retry 4xx errors (except 429 - too many requests)
                    if (response.status >= 400 && response.status < 500 && response.status !== 429) {
                        const errorData = await response.json().catch(() => ({}));
                        return {
                            success: false,
                            error: errorData.detail || `HTTP ${response.status}`,
                            status: response.status,
                            headers: responseHeaders
                        };
                    }

                    // Success or retryable error
                    if (response.ok) {
                        const data = await response.json();
                        return {
                            success: true,
                            data,
                            status: response.status,
                            headers: responseHeaders
                        };
                    }

                    // 5xx or 429 errors - retry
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

                    // Don't retry on abort (user cancelled or timeout)
                    if (lastError.name === 'AbortError') {
                        return {
                            success: false,
                            error: 'Request timeout'
                        };
                    }

                    // Retry on network errors
                    if (attempt < maxRetries) {
                        const delay = Math.pow(2, attempt - 1) * retryDelay;
                        await new Promise(resolve => setTimeout(resolve, delay));
                        continue;
                    }

                    return {
                        success: false,
                        error: lastError.message || 'Network error'
                    };
                }
            }

            return {
                success: false,
                error: lastError?.message || 'Unknown error'
            };
        },
        [router]
    );

    return fetchWithRetry;
}

/**
 * Helper function for one-off API calls without a component.
 * Use the hook (`useAuthFetch`) in React components instead.
 *
 * ✓ USES HTTPONLY COOKIES: Token is automatically sent via secure cookies
 */
export async function apiFetch<T,>(
    url: string,
    options: FetchOptions = {}
): Promise<FetchResponse<T>> {
    const { maxRetries = 3, retryDelay = 1000, ...fetchOptions } = options;

    // No need to get token from localStorage - it's in HttpOnly cookie and
    // will be automatically sent when credentials: 'include' is set

    const headers: Record<string, string> = {};

    // Only set Content-Type if body is not FormData
    // FormData should let the browser set multipart/form-data automatically
    if (!(fetchOptions.body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
    }

    // Merge with existing headers if provided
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
                    error: 'Unauthorized',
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
                    error: error instanceof Error ? error.message : 'Network error'
                };
            }
            await new Promise(resolve =>
                setTimeout(resolve, Math.pow(2, attempt - 1) * retryDelay)
            );
        }
    }

    return { success: false, error: 'Unknown error' };
}
