"use client";

import React from 'react';
import withAuth from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { GroupsContent } from '@/components/group/GroupsContent';

const GroupsPage = () => {
  return (
    <div>
      <Navbar />
      <GroupsContent />
    </div>
  );
};

export default withAuth(GroupsPage);
