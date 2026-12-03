"use client";

import { useEffect } from 'react';
import { useRouter } from "next/navigation";
import avecAuthentification from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { useUser } from '@/components/user/UserContext';
import { peutAcceder } from "@/lib/roles";
import Sauvegardes from '@/components/settings/dashboard/sauvegardes';

const SauvegardesPage = () => {
  const { user: currentUser } = useUser();

  // Garde au niveau de la page, comme /organizations : SuperAdmin seulement
  const routeur = useRouter();
  const roleAutorise = peutAcceder(currentUser?.roles, "/sauvegardes");
  useEffect(() => {
    if (currentUser && !roleAutorise) routeur.replace("/dashboard");
  }, [currentUser, roleAutorise, routeur]);

  if (!currentUser || !roleAutorise) {
    return null;
  }

  return (
    <div>
      <Navbar />
      <Sauvegardes />
    </div>
  );
};

export default avecAuthentification(SauvegardesPage);
