"use client";

import React from 'react';
import withAuth from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import UsersManagementContent from '@/components/settings/dashboard/users-management';

const UsersPage = () => {
  return (
    <div>
      <Navbar />
      <UsersManagementContent />
    </div>
  );
};

export default withAuth(UsersPage);
