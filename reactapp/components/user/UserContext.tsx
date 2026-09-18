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
  const fetchUserData = useCallback(async () => {

    try {
      // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
      const result = await authFetch<User>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`, {
        method: 'GET',
      });

      if (result.success && result.data) {
        setUser(result.data);
      } else {
        setUser(null);
      }
    } catch (error) {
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

    // Only fetch if: (1) not on auth page AND (2) user data not already loaded
    // This ensures a single fetch on mount, plus explicit refetch on login (in login-form.tsx)
    // prevents unnecessary refetches on every route navigation
    if (!isAuthPage && !user) {
      fetchUserData().then(r => r);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, pathname]);

  // Memoize context value to prevent unnecessary re-renders of all consumers
  // setUser and fetchUserData are stable (returned by useState and useCallback respectively)
  // so this only re-creates the object when user changes (login/logout)
  const contextValue = useMemo(
    () => ({ user, setUser, fetchUserData }),
    [user, setUser, fetchUserData]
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
    throw new Error('useUser must be used within a UserProvider');
  }
  return context;
};
