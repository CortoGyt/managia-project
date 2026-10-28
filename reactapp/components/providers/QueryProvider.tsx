/**
 * Enveloppe du fournisseur React Query
 *
 * Fournit une configuration QueryClient partagée pour tous les hooks de récupération
 * de données de l'application. Il doit envelopper tous les composants utilisant useQuery/useMutation.
 */

'use client';

import React, { ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from 'react-query';

// Instance QueryClient partagée avec la configuration par défaut
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000, // 5 minutes
      cacheTime: 10 * 60 * 1000, // 10 minutes
      retry: 1,
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: 1,
    },
  },
});

interface QueryProviderProps {
  children: ReactNode;
}

export function QueryProvider({ children }: QueryProviderProps) {
  return (
    <QueryClientProvider client={queryClient}>
      {children}
    </QueryClientProvider>
  );
}
