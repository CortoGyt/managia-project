"use client";

import React, { useEffect } from 'react';
import { useRouter } from "next/navigation";
import avecAuthentification from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { useUser } from '@/components/user/UserContext';
import { peutAcceder } from "@/lib/roles";
import Organizations from '@/components/settings/dashboard/organisations';

const OrganizationsPage = () => {
  const { user: currentUser } = useUser();

  // Garde au niveau de la page, par homogénéité avec /sessions, /groups, /models, /budgets
  const routeur = useRouter();
  const roleAutorise = peutAcceder(currentUser?.roles, "/organizations");
  useEffect(() => {
    if (currentUser && !roleAutorise) routeur.replace("/dashboard");
  }, [currentUser, roleAutorise, routeur]);

  if (!currentUser || !roleAutorise) {
    return null;
  }

  return (
    <div>
      <Navbar />
      <Organizations />
    </div>
  );
};

export default avecAuthentification(OrganizationsPage);
