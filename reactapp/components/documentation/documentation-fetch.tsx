"use client";

import { useEffect, useState } from 'react';
import { DocumentationLink } from "@/types";
import { useAuthFetch } from "@/hooks/useAuthFetch";

// Charge toute la documentation en une fois ; le filtrage par catégorie se fait dans la page.
const useFetchDocumentation = () => {
  const [docs, setDocs] = useState<DocumentationLink[]>([]);
  const [error, setError] = useState<string | null>(null);
  const authFetch = useAuthFetch();

  useEffect(() => {
    const recupererDocumentation = async () => {
      try {
        setError(null);
        // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
        const result = await authFetch<DocumentationLink[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/documentation/all_docs/`,
          { method: 'GET' }
        );

        if (result.success && result.data) {
          setDocs(result.data);
        } else {
          throw new Error("La réponse du réseau n'est pas valide");
        }
      } catch {
        setError("Impossible de charger la documentation.");
      }
    };

    recupererDocumentation();
  }, [authFetch]);

  return { docs, error };
};

export default useFetchDocumentation;
