"use client";

import React, { createContext, useContext, useState, ReactNode, useEffect, useCallback, useMemo } from 'react';
import { usePathname } from 'next/navigation';
import {User, UserContextType } from "@/types";
import { useAuthFetch } from "@/hooks/useAuthFetch";


const UserContext = createContext<UserContextType | undefined>(undefined);

export const UserProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const authFetch = useAuthFetch();
  const pathname = usePathname();
  const recupererDonneesUtilisateur = useCallback(async () => {

    try {
      // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
      const result = await authFetch<User>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`, {
        method: 'GET',
      });

      if (result.success && result.data) {
        setUser(result.data);
      } else {
        setUser(null);
      }
    } catch (error) {
      setUser(null); // Réinitialise éventuellement l'utilisateur à null en cas d'erreur
    }
  }, [authFetch]);

  useEffect(() => {
    // Ne charge pas les données utilisateur sur les pages d'authentification (connexion, inscription, réinitialisation du mot de passe, etc.)
    // Ces pages n'ont pas besoin du contexte utilisateur et provoqueraient des erreurs 401
    const isAuthPage = pathname?.includes('/sign-in') ||
                       pathname?.includes('/sign-up') ||
                       pathname?.includes('/auth/') ||
                       pathname?.includes('/landing');

    // Ne charge que si : (1) on n'est pas sur une page d'authentification ET (2) les données utilisateur ne sont pas déjà chargées
    // Cela garantit un seul chargement au montage, plus un rechargement explicite à la connexion (dans login-form.tsx),
    // et évite des rechargements inutiles à chaque navigation
    if (!isAuthPage && !user) {
      recupererDonneesUtilisateur().then(r => r);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  // Mémorise la valeur du contexte pour éviter des rendus inutiles de tous les consommateurs
  // setUser et recupererDonneesUtilisateur sont stables (renvoyés respectivement par useState et useCallback),
  // donc l'objet n'est recréé que lorsque user change (connexion/déconnexion)
  const contextValue = useMemo(
    () => ({ user, setUser, fetchUserData: recupererDonneesUtilisateur }),
    [user, setUser, recupererDonneesUtilisateur]
  );

  return (
    <UserContext.Provider value={contextValue}>
      {children}
    </UserContext.Provider>
  );
};

export const useUser = () => {
  const context = useContext(UserContext);
  if (context === undefined) {
    throw new Error('useUser doit être utilisé dans un UserProvider');
  }
  return context;
};
