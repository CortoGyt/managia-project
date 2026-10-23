import React, { useEffect } from 'react';
import { useRouter } from "next/navigation";
import { useUser } from '@/components/user/UserContext';
import { peutAcceder } from "@/lib/roles";
import OrganisationsManagement from '@/components/settings/dashboard/organisations-management';

const Organizations = () => {
  const { user: currentUser } = useUser();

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
      <OrganisationsManagement />
    </div>
  );
};

export default Organizations;
