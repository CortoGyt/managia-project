/**
 * Hook personnalisé de gestion des sessions
 *
 * Fournit la gestion d'état et des méthodes pratiques pour les opérations sur les sessions
 */

'use client';

import { useState, useCallback } from 'react';
import {
  sessionService,
  SessionResponse,
  SessionCreateRequest,
  SessionUpdateRequest,
} from '@/services/sessionService';

export const useSession = () => {
  const [sessions, setSessions] = useState<SessionResponse[]>([]);
  const [currentSession, setCurrentSession] = useState<SessionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Récupère toutes les sessions
  const fetchAllSessions = useCallback(
    async (groupId?: string, status?: 'En cours' | 'Terminé') => {
      setLoading(true);
      setError(null);
      try {
        const data = await sessionService.getAllSessions(groupId, status);
        setSessions(data);
        return data;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Échec du chargement des sessions';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  // Récupère une seule session
  const fetchSession = useCallback(async (sessionId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await sessionService.getSession(sessionId);
      setCurrentSession(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec du chargement de la session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Crée une session
  const createSession = useCallback(async (data: SessionCreateRequest) => {
    setLoading(true);
    setError(null);
    try {
      const newSession = await sessionService.createSession(data);
      setSessions((prev) => [...prev, newSession]);
      return newSession;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec de la création de la session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Met à jour une session
  const updateSession = useCallback(
    async (sessionId: string, data: SessionUpdateRequest) => {
      setLoading(true);
      setError(null);
      try {
        const updated = await sessionService.updateSession(sessionId, data);
        setSessions((prev) =>
          prev.map((s) => (s._id === sessionId ? updated : s))
        );
        if (currentSession?._id === sessionId) {
          setCurrentSession(updated);
        }
        return updated;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Échec de la mise à jour de la session';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentSession]
  );

  // Supprime une session
  const deleteSession = useCallback(async (sessionId: string) => {
    setLoading(true);
    setError(null);
    try {
      await sessionService.deleteSession(sessionId);
      setSessions((prev) => prev.filter((s) => s._id !== sessionId));
      if (currentSession?._id === sessionId) {
        setCurrentSession(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec de la suppression de la session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [currentSession]);

  // Marque une session comme terminée
  const markSessionComplete = useCallback(async (sessionId: string) => {
    setLoading(true);
    setError(null);
    try {
      const updated = await sessionService.markSessionComplete(sessionId);
      setSessions((prev) =>
        prev.map((s) => (s._id === sessionId ? updated : s))
      );
      if (currentSession?._id === sessionId) {
        setCurrentSession(updated);
      }
      return updated;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Échec de la clôture de la session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [currentSession]);

  return {
    // État
    sessions,
    currentSession,
    loading,
    error,

    // Actions
    fetchAllSessions,
    fetchSession,
    createSession,
    updateSession,
    deleteSession,
    markSessionComplete,

    // Nettoyage
    clearError: () => setError(null),
    clearCurrent: () => setCurrentSession(null),
  };
};
