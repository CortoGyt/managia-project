"use client";

import React from 'react';
import withAuth from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import Organizations from '@/components/settings/dashboard/organisations';

const OrganizationsPage = () => {
  return (
    <div>
      <Navbar />
      <Organizations />
    </div>
  );
};

export default withAuth(OrganizationsPage);
