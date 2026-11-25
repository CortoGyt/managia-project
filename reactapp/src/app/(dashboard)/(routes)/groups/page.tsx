"use client";

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import avecAuthentification from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { GroupsContent } from '@/components/group/GroupsContent';
import { useUser } from '@/components/user/UserContext';
import { peutAcceder } from '@/lib/roles';

const GroupsPage = () => {
  const routeur = useRouter();
  const { user } = useUser();
  const roleAutorise = peutAcceder(user?.roles, '/groups');

  // Un rôle refusé est ramené à l'accueil (le backend refuse déjà les données)
  useEffect(() => {
    if (user && !roleAutorise) routeur.replace('/dashboard');
  }, [user, roleAutorise, routeur]);

  if (!user || !roleAutorise) {
    return null;
  }

  return (
    <div>
      <Navbar />
      <GroupsContent />
    </div>
  );
};

export default avecAuthentification(GroupsPage);
