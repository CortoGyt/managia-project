"use client";

import React, { createContext, useContext, useState, ReactNode, useEffect, useCallback } from 'react';
import {User, UserContextType } from "@/types";
import { useAuthFetch } from "@/hooks/useAuthFetch";


const UserContext = createContext<UserContextType | undefined>(undefined);

export const UserProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const authFetch = useAuthFetch();

  const fetchUserData = useCallback(async () => {
    try {
      // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<User>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`, {
        method: 'GET',
      });

      if (result.success && result.data) {
        setUser(result.data);
      } else {
        console.error('Failed to fetch user data:', result.error);
        setUser(null);
      }
    } catch (error) {
      console.error('Erreur lors de la récupération des données utilisateur', error);
      setUser(null); // Optionally reset user to null on error
    }
  }, [authFetch]);

  useEffect(() => {
    fetchUserData().then(r => r);
  }, [fetchUserData]);

  return (
    <UserContext.Provider value={{user, setUser, fetchUserData}}>
      {children}
    </UserContext.Provider>
  );
};

export const useUser = () => {
  const context = useContext(UserContext);
  if (context === undefined) {
    throw new Error('useUser must be used within a UserProvider');
  }
  return context;
};
