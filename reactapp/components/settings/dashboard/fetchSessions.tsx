"use client";

import React, { useState, useEffect } from 'react';
import { Session } from '@/types';
import { Card } from '@/components/ui/Card';
import { Accordion, AccordionItem, AccordionTrigger, AccordionContent } from '@/components/ui/accordion';
import { Button } from "@/components/ui/button";
import { Send, UserCog } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { formatDateTime, isSessionActuallyOver } from "@/lib/utils";
import ActivationLinkBox from "@/components/settings/dashboard/ActivationLinkBox";

const ActiveSessions: React.FC = () => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [filteredSessions, setFilteredSessions] = useState<Session[]>([]);
  const [currentUserId, setCurrentUserId] = useState<string | null>(null);
  const [currentUserRoles, setCurrentUserRoles] = useState<string[]>([]);
  const [currentUserOrgId, setCurrentUserOrgId] = useState<string | null>(null);
  const [currentUserGroupIds, setCurrentUserGroupIds] = useState<string[]>([]);
  const [organizations, setOrganizations] = useState<{ id: string; name: string }[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [membres, setMembres] = useState<Record<string, { id: string; email: string; roles: string[] }[]>>({});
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
          setCurrentUserGroupIds(result.data.group_ids || []);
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

          // Les participants d'une session sont les membres de son groupe
          const groupIds = Array.from(new Set(result.data.map((s) => s.group_id).filter(Boolean))) as string[];
          const entries = await Promise.all(
            groupIds.map(async (groupId) => {
              const membresResult = await authFetch<{ id: string; email: string; roles: string[] }[]>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/groups/${groupId}/members/details`,
                { method: 'GET' }
              );
              // Seuls les Formateurs et les Formés sont listés comme participants
              const participants = (membresResult.success && membresResult.data ? membresResult.data : [])
                .filter((m) => m.roles?.some((role) => role === 'Formateur' || role === 'Formé'));
              return [groupId, participants] as const;
            })
          );
          setMembres(Object.fromEntries(entries));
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

  // Même règle que _check_management_permission côté back : SuperAdmin et Admin peuvent
  // toujours agir sur les participants d'une session qu'ils voient ; un Formateur ne le peut
  // que s'il est lui-même membre direct du groupe de la session (pas seulement son animateur).
  const peutGererParticipants = (session: Session): boolean => {
    if (currentUserRoles.includes('SuperAdmin') || currentUserRoles.includes('Admin')) {
      return true;
    }
    if (currentUserRoles.includes('Formateur')) {
      return !!session.group_id && currentUserGroupIds.includes(session.group_id);
    }
    return false;
  };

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

  const handleDialogClose = () => {
    setIsDialogOpen(false);
  };

  if (error) {
    return <p>{error}</p>;
  }

  if (loading) {
    return <p>Chargement des sessions actives…</p>;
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

      {filteredSessions.length === 0 && (
        <p className="font-normal text-gray-600">Aucune session à afficher.</p>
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
              {(membres[session.group_id || ''] || []).map((membre) => (
                    <li key={membre.id} className="flex py-1 justify-between">
                      <div className="flex items-center">
                        {membre.email}
                        <span className={`ml-2 px-2 py-0.5 rounded text-white text-xs font-semibold ${
                          membre.roles.includes('Formateur') ? 'bg-blue-600' : 'bg-gray-500'
                        }`}>
                          {membre.roles.includes('Formateur') ? 'Formateur' : 'Formé'}
                        </span>
                      </div>
                      <div className="flex">
                        {peutGererParticipants(session) && (
                          <Button className="text-white ml-2 dark:bg-[#111827]"
                                  onClick={() => handleResendEmail(membre.email)}>
                            <Send/>
                          </Button>
                        )}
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
