"use client";

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useUser } from '@/components/user/UserContext';
import { Card } from '@/components/ui/Card';
import PromptDownloadModal from '@/components/prompt/PromptDownloadModal';
import { Button } from '../ui/button';

const SettingsPage: React.FC = () => {
  const { user, fetchUserData } = useUser();
  const [isModalOpen, setIsModalOpen] = useState(false);
  const router = useRouter();

  useEffect(() => {
    if (!user) {
      fetchUserData();
    }
  }, [user, fetchUserData]);

  useEffect(() => {
    if (!user) {
      router.push('/settings');
    }
  }, [user, router]);


  const handleDownloadClick = () => {
    setIsModalOpen(true);
  };

  const handleCloseModal = () => {
    setIsModalOpen(false);
  };

  if (!user) {
    return <div>Loading...</div>;
  }

  return (
      <div className="settings-page px-4 md:px-20 lg:px-32 dark:bg-[#111827] space-y-6">
        <Card className=" mx-2 p-4 text-black dark:text-white
       items-center grid grid-cols-2 justify-center font-semibold">
          <div className="user-details m-4 ">
            <p><strong>Email:</strong> {user.email}</p>
          </div>
          <Button onClick={handleDownloadClick}
                  className=" justify-items-end dark:bg-white bg-[#111827] dark:hover:bg-white dark:hover:text-black btn-download ">Mes
            Prompts en PDF</Button>
        </Card>
        <PromptDownloadModal isOpen={isModalOpen} onRequestClose={handleCloseModal}
                             onDownloadOnly={handleCloseModal}/>
      </div>

  );
};


export default SettingsPage;
