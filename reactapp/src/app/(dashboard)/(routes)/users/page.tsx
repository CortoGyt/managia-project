"use client";

import React, { useEffect } from 'react';
import { useRouter } from "next/navigation";
import avecAuthentification from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { useUser } from "@/components/user/UserContext";
import { peutAcceder } from "@/lib/roles";
import UsersManagementContent from '@/components/settings/dashboard/users-management';

const UsersPage = () => {
  const { user: currentUser } = useUser();

  // Garde au niveau de la page, par homogénéité avec /sessions, /groups, /models, /budgets
  const routeur = useRouter();
  const roleAutorise = peutAcceder(currentUser?.roles, "/users");
  useEffect(() => {
    if (currentUser && !roleAutorise) routeur.replace("/dashboard");
  }, [currentUser, roleAutorise, routeur]);

  if (!currentUser || !roleAutorise) {
    return null;
  }

  return (
    <div>
      <Navbar />
      <UsersManagementContent />
    </div>
  );
};

export default avecAuthentification(UsersPage);
