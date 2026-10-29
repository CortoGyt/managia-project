import React from 'react';
import OrganisationsManagement from '@/components/settings/dashboard/organisations-management';

// Garde de rôle : déplacée dans page.tsx (B3), ce composant suppose l'accès déjà vérifié
const Organizations = () => {
  return (
    <div>
      <OrganisationsManagement />
    </div>
  );
};

export default Organizations;
