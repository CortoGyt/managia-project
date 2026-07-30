"use client";

import React from 'react';
import withAuth from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import Support from '@/components/settings/dashboard/support';

const SupportPageContent = () => {
  return (
    <div>
      <Navbar />
      <Support />
    </div>
  );
};

export default withAuth(SupportPageContent);
