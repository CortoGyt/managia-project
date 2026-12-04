"use client";

import { useEffect } from 'react';
import { useRouter } from "next/navigation";
import avecAuthentification from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { useUser } from '@/components/user/UserContext';
import { peutAcceder } from "@/lib/roles";
import Facturation from '@/components/settings/dashboard/facturation';

const FacturationPage = () => {
  const { user: currentUser } = useUser();

  // Garde au niveau de la page : SuperAdmin et Admin
  const routeur = useRouter();
  const roleAutorise = peutAcceder(currentUser?.roles, "/facturation");
  useEffect(() => {
    if (currentUser && !roleAutorise) routeur.replace("/dashboard");
  }, [currentUser, roleAutorise, routeur]);

  if (!currentUser || !roleAutorise) {
    return null;
  }

  return (
    <div>
      <Navbar />
      <Facturation />
    </div>
  );
};

export default avecAuthentification(FacturationPage);
