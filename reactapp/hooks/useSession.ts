/**
 * Custom hook for managing sessions
 *
 * Provides state management and convenience methods for session operations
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

  // Fetch all sessions
  const fetchAllSessions = useCallback(
    async (groupId?: string, status?: 'En cours' | 'Terminé') => {
      setLoading(true);
      setError(null);
      try {
        const data = await sessionService.getAllSessions(groupId, status);
        setSessions(data);
        return data;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to fetch sessions';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  // Fetch single session
  const fetchSession = useCallback(async (sessionId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await sessionService.getSession(sessionId);
      setCurrentSession(data);
      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Create session
  const createSession = useCallback(async (data: SessionCreateRequest) => {
    setLoading(true);
    setError(null);
    try {
      const newSession = await sessionService.createSession(data);
      setSessions((prev) => [...prev, newSession]);
      return newSession;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to create session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  // Update session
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
        const message = err instanceof Error ? err.message : 'Failed to update session';
        setError(message);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [currentSession]
  );

  // Delete session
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
      const message = err instanceof Error ? err.message : 'Failed to delete session';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [currentSession]);

  // Mark session complete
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
      const message = err instanceof Error ? err.message : 'Failed to mark session complete';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [currentSession]);

  return {
    // State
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

    // Cleanup
    clearError: () => setError(null),
    clearCurrent: () => setCurrentSession(null),
  };
};
