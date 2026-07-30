import React from 'react';
import { useUser } from '@/components/user/UserContext';
import NoticeUserForm from '@/components/settings/dashboard/notice-user-form';
import FetchComments from "@/components/settings/dashboard/fetchComment";

const Support = () => {
  const { user: currentUser } = useUser();

  if (!currentUser || !["Admin", "Formateur", "Formé"].includes(currentUser.roles?.[0])) {
    return null;
  }

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Support</h1>
      <div className="text-sm text-muted-foreground mb-4">
        <NoticeUserForm />
      </div>
      <div className="mt-4 p-2">
        <FetchComments/>
      </div>
    </div>
  );
};

export default Support;
