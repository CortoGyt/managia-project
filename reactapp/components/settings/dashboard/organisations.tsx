import React from 'react';
import { useUser } from '@/components/user/UserContext';
import OrganisationsManagement from '@/components/settings/dashboard/organisations-management';

const Organizations = () => {
  const { user: currentUser } = useUser();

  if (!currentUser || !["SuperAdmin"].includes(currentUser.roles?.[0])) {
    return null;
  }

  return (
    <div>
      <OrganisationsManagement />
    </div>
  );
};

export default Organizations;
