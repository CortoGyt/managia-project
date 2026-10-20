"use client";

import React, { useState, useEffect } from 'react';
import { Session } from '@/types';
import { Card } from '@/components/ui/Card';
import { Accordion, AccordionItem, AccordionTrigger, AccordionContent } from '@/components/ui/accordion';
import { Button } from "@/components/ui/button";
import { Send, UserCog } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { isSessionActuallyOver } from "@/lib/utils";
import ActivationLinkBox from "@/components/settings/dashboard/ActivationLinkBox";

const formatDateTime = (dateTimeString: string | number | Date) => {
  const options = {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  };
  const date = new Date(dateTimeString);
  return date.toLocaleString('fr-FR');
};

const ActiveSessions: React.FC = () => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [filteredSessions, setFilteredSessions] = useState<Session[]>([]);
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [currentUserRoles, setCurrentUserRoles] = useState<string[]>([]);
  const [currentUserOrgId, setCurrentUserOrgId] = useState<string | null>(null);
  const [organizations, setOrganizations] = useState<{ id: string; name: string }[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [users, setUsers] = useState<{ email: string }[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [isDialogOpen, setIsDialogOpen] = useState<boolean>(false);
  const [activationLink, setActivationLink] = useState<{ email: string; path: string } | null>(null);
  const router = useRouter();
  const authFetch = useAuthFetch();

  useEffect(() => {
    const fetchCurrentUser = async () => {
      try {
        //  Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
        const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/users/me`, {
          method: 'GET',
        });
        if (result.success && result.data) {
          setCurrentUserId(result.data.id);
          setCurrentUserRoles(result.data.roles || []);
          setCurrentUserOrgId(result.data.organism_id || null);
          return (result.data.roles || []) as string[];
        } else {
          throw new Error("Échec du chargement de l'utilisateur courant");
        }
      } catch (err) {
        setError("Échec du chargement des informations de l'utilisateur courant");
      }
    };

    const fetchOrganizations = async () => {
      try {
        //  Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
        const result = await authFetch<any[]>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`, {
          method: 'GET',
        });
        if (result.success && result.data) {
          const orgs = result.data.map((org: any) => ({
            id: org._id || org.id,
            name: org.nom || org.name || 'Sans nom'
          }));
          setOrganizations(orgs);
          if (orgs.length > 0) {
            setSelectedOrgId(orgs[0].id);
          }
        }
      } catch (err) {
        // Aucune erreur à signaler : les organismes ne servent qu'au sélecteur du SuperAdmin
      }
    };

    const fetchSessions = async () => {
      try {
        //  Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
        const result = await authFetch<Session[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/all_session/`,
          { method: 'GET' }
        );
        if (result.success && result.data) {
          setSessions(result.data);
        } else {
          throw new Error("La réponse du réseau n'est pas valide");
        }
      } catch (err) {
        setError('Échec du chargement des sessions actives');
      } finally {
        setLoading(false);
      }
    };

    fetchCurrentUser().then((roles) => {
      fetchSessions();
      // La liste des organismes est réservée au SuperAdmin (403 sinon)
      if (roles?.includes('SuperAdmin')) {
        fetchOrganizations();
      }
    });
  }, [authFetch]);

  useEffect(() => {
    if (currentUserRoles.includes('SuperAdmin')) {
      // SuperAdmin : filtre selon l'organisme sélectionné
      if (selectedOrgId) {
        const orgSessions = sessions.filter(session => session.organization_id === selectedOrgId);
        setFilteredSessions(orgSessions);
      } else {
        setFilteredSessions([]);
      }
    } else if (currentUserRoles.includes('Admin')) {
      // Admin : filtre selon son propre organisme
      const orgSessions = sessions.filter(session => session.organization_id === currentUserOrgId);
      setFilteredSessions(orgSessions);
    } else if (currentUserId) {
      // Autres rôles : filtre selon formateur_id
      const userSessions = sessions.filter(session => session.formateur_id === currentUserId);
      setFilteredSessions(userSessions);
    }
  }, [sessions, currentUserId, currentUserRoles, selectedOrgId, currentUserOrgId]);

  const handleResendEmail = async (email: string) => {
    try {
      //  Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
      const result = await authFetch<{ message?: string; activation_path?: string }>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/send-password-reset/${encodeURIComponent(email)}`,
        { method: 'POST' }
      );

      if (result.success && result.data) {
        if (result.data.activation_path) {
          // Envoi de mail désactivé : le formateur transmet lui-même le lien
          setActivationLink({ email, path: result.data.activation_path });
        } else {
          alert(`Invitation renvoyée à : ${email}`);
        }
      } else {
        alert(`Échec du renvoi de l'invitation : ${result.error}`);
      }
    } catch (error) {
      alert("Échec du renvoi de l'invitation. Veuillez réessayer.");
    }
  };
  const handleDeleteSession = async (sessionId: string) => {
    if (confirm("Êtes-vous sûr de vouloir supprimer cette session ?")) {
      try {
        //  Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
        const result = await authFetch<any>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/sessions/delete/${sessionId}`,
          { method: 'DELETE' }
        );

        if (!result.success) {
          alert(`Échec de la suppression de la session : ${result.error}`);
          return;
        }

        // Met à jour l'état pour retirer la session supprimée
        setSessions(prevSessions => prevSessions.filter(session => session._id !== sessionId));
        alert("Session supprimée avec succès");
      } catch (error) {
        alert("Échec de la suppression. Veuillez réessayer.");
      }
    }
  };

  const getStatusIndicator = (email: string) => {
    const user = users.find((user) => user.email === email);
    return (
      <span
        className={`h-3 w-3 rounded-full mr-2 ${user ? 'bg-green-500' : 'bg-red-500'}`}
        title={user ? 'Inscrit' : 'Non inscrit'}
      />
    );
  };

  const handleDialogClose = () => {
    setIsDialogOpen(false);
  };

  if (error) {
    return <p>{error}</p>;
  }

  return (
    <Card className="p-4 m-4 border font-semibold text-black dark:bg-white shadow-gray-700 shadow-md dark:shadow-md dark:shadow-slate-400">
      <h2 className=" items-center text-2xl mb-4 p-2 border-b-2 border-black">Sessions Actives</h2>

      {activationLink && (
        <ActivationLinkBox
          email={activationLink.email}
          path={activationLink.path}
          onClose={() => setActivationLink(null)}
        />
      )}

      {currentUserRoles.includes('SuperAdmin') && organizations.length > 0 && (
        <div className="mb-4 flex items-center gap-2">
          <label htmlFor="org-select" className="font-semibold">Organisme:</label>
          <select
            id="org-select"
            value={selectedOrgId || ''}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="border border-gray-300 rounded px-3 py-2 bg-white text-black"
          >
            {organizations.map((org) => (
              <option key={org.id} value={org.id}>
                {org.name}
              </option>
            ))}
          </select>
        </div>
      )}

      <Accordion type="single" collapsible>
        {filteredSessions.map((session) => (
          <AccordionItem key={session._id} value={session._id}>
            <AccordionTrigger className="text-xl">
              <div className="flex justify-between items-center w-full">
                <span>{session.session_name} ({session.formateur_name})</span>
                <span className={`px-3 py-1 rounded text-white text-sm font-semibold ${
                  isSessionActuallyOver(session) ? 'bg-gray-500' : 'bg-green-500'
                }`}>
                  {isSessionActuallyOver(session) ? 'Terminé' : 'En cours'}
                </span>
              </div>
            </AccordionTrigger>
            <AccordionContent>
              <h1 className="text-lg font-normal mb-4">
                {formatDateTime(session.start_time)}
              </h1>
              <div className="flex flex-col mt-4">
                <h3 className="text-lg flex-col-1 font-bold mb-2">Participants</h3>
                <Button className=" flex-col-2 text-white bg-red-500" onClick={() => handleDeleteSession(session._id)}>
                  Supprimer la session
                </Button>

              </div>

              <ul className="grid-cols-1 mt-4">
              {(session.emails || []).map((email, index) => (
                    <li key={index} className="flex py-1 justify-between">
                      <div className="flex items-center">
                        {getStatusIndicator(email)}
                        {email}
                      </div>
                      <div className="flex">
                        <Button className="text-white ml-2 dark:bg-[#111827]"
                                onClick={() => handleResendEmail(email)}>
                          <Send/>
                        </Button>
                      </div>
                    </li>
                ))}
              </ul>

            </AccordionContent>
          </AccordionItem>
        ))}
      </Accordion>
    </Card>
  );
};

export default ActiveSessions;
