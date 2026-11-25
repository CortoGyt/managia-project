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

  const seDeconnecter = async () => {
    try {
      // Appelle l'endpoint de déconnexion pour effacer le cookie HttpOnly
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/auth/logout`, {
        method: 'POST',
        credentials: 'include', // Envoie le cookie HttpOnly
      });

      if (!response.ok) {
        // Échec de la requête de déconnexion
      }
    } catch (error) {
      // Erreur pendant la déconnexion
    } finally {
      // Efface le contexte utilisateur avant la redirection
      setUser(null);
      // Redirige vers la connexion quelle que soit la réponse de l'API
      router.push('/sign-in');
    }
  };

  const gererClicDeconnexion = () => {
    setIsLogout(true);
    setIsModalOpen(true);
    setShouldFetch(true);
  };

  const gererFermetureModale = () => {
    setIsModalOpen(false);
    if (isLogout) {
      seDeconnecter();
    }
  };

  const gererTelechargementSeul = async () => {
    const element = document.getElementById('prompts-list');
    if (element) {
      const canvas = await html2canvas(element);
      const imgData = canvas.toDataURL('image/png');
      const pdf = new jsPDF('p', 'cm', 'a4', true);
      const imgProps = pdf.getImageProperties(imgData);
      const pdfWidth = pdf.internal.pageSize.getWidth();
      const pdfHeight = (imgProps.height * pdfWidth) / imgProps.width;
      pdf.addImage(imgData, 'PNG', 0, 0, pdfWidth, pdfHeight);
      pdf.save('requetes.pdf');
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
        onClick={gererClicDeconnexion}
        className={'h-9 border rounded-lg hover:shadow-md transition cursor-pointer'}
      >
        <div className={'flex items-center text-center font-semibold'}>
          <div className={'flex p-1'}>
            <span>Déconnexion</span>
          </div>
          <div className={'mr-1 flex text-red-500'}>
            <FaSignOutAlt />
          </div>
        </div>
      </div>

      {user && (
        <PromptDownloadModal
          isOpen={isModalOpen}
          onRequestClose={gererFermetureModale}
          onDownloadOnly={gererTelechargementSeul}
        />
      )}
    </>
  );
};

export default LogoutButton;
