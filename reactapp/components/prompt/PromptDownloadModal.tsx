"use client";

import React, { useState, useEffect } from 'react';
import Modal from 'react-modal';
import pdfMake from 'pdfmake/build/pdfmake';
import pdfFonts from 'pdfmake/build/vfs_fonts';
import { Card } from '@/components/ui/Card';
import { PromptDownloadModalProps } from '@/types';
import useFetchAll from '@/src/hooks/FetchAllPrompt';
import FormatedPrompts from '@/components/prompt/FormatedPrompts';
import { useUser } from '@/components/user/UserContext';
import { Button } from '@/components/ui/button';

pdfMake.vfs = pdfFonts.pdfMake.vfs;

const PromptDownloadModal: React.FC<PromptDownloadModalProps> = ({ isOpen, onRequestClose }) => {
  const { user } = useUser();
  const [downloadCount, setDownloadCount] = useState(0);
  const [isContentVisible, setIsContentVisible] = useState(false);
  const [shouldFetch, setShouldFetch] = useState(false);
  const { messages, error, FetchAll } = useFetchAll(user, shouldFetch);

  useEffect(() => {
    Modal.setAppElement('body');
  }, []);

  useEffect(() => {
    if (isOpen) {
      setShouldFetch(true);
      // On force l'appel à la base de données à chaque ouverture
      FetchAll();
    }
  }, [isOpen, FetchAll]);

  const telechargerPdf = () => {
    const docDefinition = {
      content: messages.map((message) => ({
        text: message.role === 'user'
          ? `Utilisateur : ${message.content}`
          : `IA (${message.modelused ?? 'inconnu'}) : ${message.content}`,
      })),
      defaultStyle: {
        fontSize: 12,
      },
    };

    pdfMake.createPdf(docDefinition).download(`requetes_${downloadCount + 1}.pdf`);
    setDownloadCount(downloadCount + 1);
    setShouldFetch(false);
  };

  if (error) return <div>Erreur : {error}</div>;

  return (
    <div className="rounded-0">
      <Modal
        isOpen={isOpen}
        onRequestClose={onRequestClose}
        contentLabel="Télécharger les requêtes"
        className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 bg-white dark:bg-[#111827] p-4 sm:p-10 w-[95vw] max-w-4xl max-h-90vh overflow-y-auto pointer-events-auto"
        /* pointer-events-auto : le menu mobile ouvert met pointer-events: none sur <body> */
        overlayClassName="fixed inset-0 bg-black bg-opacity-75 z-50 pointer-events-auto"
      >
        <div className="flex justify-end">
          <Button onClick={onRequestClose} className="btn-close text-black bg-white hover:bg-gray-300 p-2 mt-0 w-10 h-10">X</Button>
        </div>
        <Card className="rounded-lg p-4 flex flex-col bg-[#111827] text-white border-0 items-center w-full font-bold">
          <p className="text-center text-xl sm:text-2xl">
            Téléchargez vos requêtes sous forme de fichier PDF.
          </p>
          <p className="text-center text-base sm:text-xl">
            Vous pouvez les consulter et les télécharger à tout moment.
          </p>
          <div className="flex flex-wrap justify-center sm:justify-between">
            <Button onClick={() => setIsContentVisible(!isContentVisible)} className="btn-toggle bg-white text-black hover:bg-gray-300 p-2 m-4">
              {isContentVisible ? 'Masquer les requêtes' : 'Afficher les requêtes'}
            </Button>
            <Button onClick={telechargerPdf} className="btn-download bg-white text-black hover:bg-gray-300 p-2 m-4">
              Télécharger le PDF
            </Button>
          </div>
          <Card className="rounded-lg p-4 mt-4 w-full h-full overflow-y-auto border-0 dark:bg-[#111827]">
            <div
              id="prompts-list"
              className={`w-full flex flex-col ${isContentVisible ? '' : 'hidden'}`}
            >
              <FormatedPrompts messages={[...messages].reverse()} />
            </div>
          </Card>
        </Card>
      </Modal>
    </div>
  );
};

export default PromptDownloadModal;
