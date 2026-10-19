"use client";

import React, { useEffect, useState } from 'react';
import { useAuthFetch } from "@/hooks/useAuthFetch";

const ModelRightsDisplay: React.FC = () => {
    const [modelNames, setModelNames] = useState<string[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const authFetch = useAuthFetch();

    useEffect(() => {
        const fetchModelRights = async () => {
            try {
                setLoading(true);
                setError(null);
                const result = await authFetch<Record<string, { model_id: string; display_name: string }[]>>(
                    `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/available-models`,
                    { method: 'GET' }
                );
                if (result.success && result.data) {
                    setModelNames(Object.values(result.data).flat().map((m) => m.display_name));
                } else {
                    setError('Échec du chargement des modèles accessibles');
                }
            } catch (err) {
                setError('Échec du chargement des modèles accessibles');
            } finally {
                setLoading(false);
            }
        };

        fetchModelRights();
    }, [authFetch]);

    if (loading) {
        return <p className="text-gray-600">Chargement des modèles IA disponibles...</p>;
    }

    if (error) {
        return <p className="text-red-600">Erreur: {error}</p>;
    }

    return (
        <div className="mt-4 p-4 border-l-4 border-blue-500 bg-blue-50 dark:bg-blue-900 dark:bg-opacity-20">
            <h3 className="font-semibold text-lg mb-2">Modèles IA accessibles</h3>
            {modelNames.length > 0 ? (
                <p className="text-gray-700 dark:text-gray-300">
                    Vous avez accès aux modèles IA suivants : <span className="font-medium">{modelNames.join(', ')}</span>
                </p>
            ) : (
                <p className="text-gray-700 dark:text-gray-300">
                    Aucun modèle IA n&apos;est actuellement accessible.
                </p>
            )}
        </div>
    );
};

export default ModelRightsDisplay;
