"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { FaSignOutAlt } from 'react-icons/fa';
import PromptDownloadModal from '@/components/prompt/PromptDownloadModal';
import { useUser } from '@/components/user/UserContext';

const LogoutButton = () => {
  const { user, setUser } = useUser();
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isLogout, setIsLogout] = useState(false);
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
  };

  const gererFermetureModale = () => {
    setIsModalOpen(false);
    if (isLogout) {
      seDeconnecter();
    }
  };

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
        />
      )}
    </>
  );
};

export default LogoutButton;
