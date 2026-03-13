"use client";

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { FaSignOutAlt } from 'react-icons/fa';
import PromptDownloadModal from '@/components/prompt/PromptDownloadModal';
import { useUser } from '@/components/user/UserContext';
import useFetchAll from '@/src/hooks/FetchAllPrompt';
import html2canvas from "html2canvas";
import jsPDF from "jspdf";

const LogoutButton = () => {
  const { user, setUser } = useUser();
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isLogout, setIsLogout] = useState(false);
  const [shouldFetch, setShouldFetch] = useState(false);
  const { messages } = useFetchAll(user, shouldFetch);
  const router = useRouter();

  const logout = async () => {
    try {
      // ✅ Call logout endpoint to clear HttpOnly cookie
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/login/logout`, {
        method: 'GET',
        credentials: 'include', // Send HttpOnly cookie
      });
      
      if (!response.ok) {
        console.error('Logout failed:', response.status);
      }
    } catch (error) {
      console.error('Error during logout:', error);
    } finally {
      // Clear user context before redirecting
      setUser(null);
      // Redirect to login regardless of API response
      router.push('/sign-in');
    }
  };

  const handleLogoutClick = () => {
    setIsLogout(true);
    setIsModalOpen(true);
    setShouldFetch(true);
  };

  const handleCloseModal = () => {
    setIsModalOpen(false);
    if (isLogout) {
      logout();
    }
  };

  const handleDownloadOnly = async () => {
    const element = document.getElementById('prompts-list');
    if (element) {
      const canvas = await html2canvas(element);
      const imgData = canvas.toDataURL('image/png');
      const pdf = new jsPDF('p', 'cm', 'a4', true);
      const imgProps = pdf.getImageProperties(imgData);
      const pdfWidth = pdf.internal.pageSize.getWidth();
      const pdfHeight = (imgProps.height * pdfWidth) / imgProps.width;
      pdf.addImage(imgData, 'PNG', 0, 0, pdfWidth, pdfHeight);
      pdf.save('prompts.pdf');
    }
    setIsModalOpen(false);
    setShouldFetch(false); // Arrêtez le fetch après le téléchargement
  };

  useEffect(() => {
    if (isModalOpen) {
      setShouldFetch(true); // Déclenchez le fetch lorsque le modal est ouvert
    }
  }, [isModalOpen]);

  return (
    <>
      <div
        onClick={handleLogoutClick}
        className={'h-9 border rounded-lg hover:shadow-md transition cursor-pointer'}
      >
        <div className={'flex items-center text-center font-semibold'}>
          <div className={'flex p-1'}>
            <span>Log out</span>
          </div>
          <div className={'mr-1 flex text-red-500'}>
            <FaSignOutAlt />
          </div>
        </div>
      </div>

      {user && (
        <PromptDownloadModal
          isOpen={isModalOpen}
          onRequestClose={handleCloseModal}
          onDownloadOnly={handleDownloadOnly}
        />
      )}
    </>
  );
};

export default LogoutButton;
