"use client";

import { useEffect, useState } from 'react';
import { DocumentationLink } from "@/types";
import { useAuthFetch } from "@/hooks/useAuthFetch";

const useFetchDocumentation = (category: string) => {
  const [docs, setDocs] = useState<DocumentationLink[]>([]);
  const [error, setError] = useState<string | null>(null);
  const authFetch = useAuthFetch();

  useEffect(() => {
    const fetchDocs = async () => {
      try {
        if (category === 'all_docs') {
          // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
          const result = await authFetch<DocumentationLink[]>(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/documentation/all_docs/`,
            { method: 'GET' }
          );
          
          if (result.success && result.data) {
            setDocs(result.data);
          } else {
            throw new Error('Network response was not ok');
          }
        } else {
          // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
          const result = await authFetch<DocumentationLink[]>(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/documentation/docs/?categorie=${category}`,
            { method: 'GET' }
          );
          
          if (result.success && result.data) {
            setDocs(result.data);
          } else {
            throw new Error('Network response was not ok');
          }
        }
      } catch (error) {
        console.error('Fetch error:', error);
      }
    };

    fetchDocs();
  }, [category, authFetch]);

  return { docs, error };
};

export default useFetchDocumentation;
