import React from 'react';
import { useUser } from '@/components/user/UserContext';
import OrganisationsManagement from '@/components/settings/dashboard/organisations-management';

const Organizations = () => {
  const { user: currentUser } = useUser();

  if (!currentUser || !currentUser.roles?.includes("SuperAdmin")) {
    return null;
  }

  return (
    <div>
      <OrganisationsManagement />
    </div>
  );
};

export default Organizations;
