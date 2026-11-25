import React, { useState } from 'react';
import { useUser } from '@/components/user/UserContext';
import NoticeUserForm from '@/components/settings/dashboard/notice-user-form';
import FetchComments from "@/components/settings/dashboard/fetchComment";

const Support = () => {
  const { user: currentUser } = useUser();
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  if (!currentUser || !currentUser.roles?.some((role: string) => ["Admin", "Formateur", "Formé", "SuperAdmin"].includes(role))) {
    return null;
  }

  const gererCommentaireEnvoye = () => {
    // Incrémente le déclencheur pour que FetchComments recharge les commentaires
    setRefreshTrigger(prev => prev + 1);
  };

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">Commentaires</h1>
      <div className="text-sm text-muted-foreground mb-4">
        {!currentUser.roles?.includes("SuperAdmin") && (
          <NoticeUserForm onSuccess={gererCommentaireEnvoye} />
        )}
      </div>
      <div className="mt-4 p-2">
        <FetchComments refreshTrigger={refreshTrigger} />
      </div>
    </div>
  );
};

export default Support;
