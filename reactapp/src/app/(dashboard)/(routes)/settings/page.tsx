"use client";

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import withAuth from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import SettingsPage from '@/components/settings/setting-content';
import { useUser } from '@/components/user/UserContext';
import { useAuthFetch } from '@/hooks/useAuthFetch';

const SettingsPageContent = () => {
  const router = useRouter();
  const { setUser } = useUser();
  const [loading, setLoading] = useState(true);
  const authFetch = useAuthFetch();

  useEffect(() => {
    const fetchUserData = async () => {
      try {
        // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
        const result = await authFetch<any>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`,
          { method: 'GET' }
        );

        if (!result.success || !result.data) {
          throw new Error(`Erreur HTTP`);
        }

        setUser(result.data);
        setLoading(false);
      } catch (error) {
        console.error('Erreur lors de la récupération des données utilisateur', error);
        router.push('/sign-in');
      }
    };

    fetchUserData();
  }, [authFetch, setUser, router]);

  if (loading) {
    return <div>Loading...</div>;
  }

  return (
    <div>
      <Navbar />
      <SettingsPage />
    </div>
  );
}

export default withAuth(SettingsPageContent);
