"use client";

import React, { createContext, useContext, useState, ReactNode, useEffect, useCallback } from 'react';
import { usePathname } from 'next/navigation';
import {User, UserContextType } from "@/types";
import { useAuthFetch } from "@/hooks/useAuthFetch";


const UserContext = createContext<UserContextType | undefined>(undefined);

export const UserProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const authFetch = useAuthFetch();
  const pathname = usePathname();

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
      console.error('Error fetching user data', error);
      setUser(null); // Optionally reset user to null on error
    }
  }, [authFetch]);

  useEffect(() => {
    // Skip fetching user data on auth pages (login, signup, password reset, etc.)
    // These pages don't require user context and would cause 401 errors
    const isAuthPage = pathname?.includes('/sign-in') || 
                       pathname?.includes('/sign-up') || 
                       pathname?.includes('/auth/') ||
                       pathname?.includes('/landing');
    
    if (!isAuthPage) {
      fetchUserData().then(r => r);
    }
  }, [fetchUserData, pathname]);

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
