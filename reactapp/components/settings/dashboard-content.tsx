"use client";

import React, { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import General from '@/components/settings/dashboard/general';
import CreateSessionForm from '@/components/settings/dashboard/Inscription-Form';
import ActiveSessions from '@/components/settings/dashboard/fetchSessions';
import Organizations from '@/components/settings/dashboard/organisations';
import Support from '@/components/settings/dashboard/support';
import Advanced from '@/components/settings/dashboard/advanced';
import ModelsConfig from '@/components/settings/dashboard/models-config';
import ModelAllocationSettings from '@/components/settings/dashboard/model-allocation';
import TemplatesManagement from '@/components/settings/dashboard/templates-management';
import SuperAdminSessionsManagement from '@/components/settings/dashboard/SuperAdminSessionsManagement';
import AdminSessionsManagement from '@/components/settings/dashboard/AdminSessionsManagement';
import FormateurSessionsManagement from '@/components/settings/dashboard/FormateurSessionsManagement';
import { useUser } from '@/components/user/UserContext';
import UsageContent from '@/components/settings/dashboard/usage';
import UsersManagementContent from '@/components/settings/dashboard/users-management';
import { GroupsContent } from '@/components/group/GroupsContent';

const Dashboard: React.FC = () => {
  const { user, fetchUserData } = useUser();
  const router = useRouter();
  const searchParams = useSearchParams();
  const section = searchParams.get('section');

  useEffect(() => {
    if (!user) {
      fetchUserData();
    }
  }, [user, fetchUserData]);

  if (!user) return <p>Loading...</p>;

  const renderContent = () => {
    switch (section) {
      case 'new-session':
        return <CreateSessionForm />;
      case 'sessions':
        return <ActiveSessions />;
      case 'sessions-management':
        return <SuperAdminSessionsManagement />;
      case 'sessions-management-admin':
        return <AdminSessionsManagement />;
      case 'sessions-management-formateur':
        return <FormateurSessionsManagement />;
      case 'organizations':
        return <Organizations />;
      case 'templates':
        return <TemplatesManagement />;
      case 'support':
        return <Support />;
      case 'advanced':
        return <Advanced />;
      case 'configuration-models':
        return <ModelsConfig />;
      case 'model-allocation':
        return <ModelAllocationSettings />;
      case 'usage':
        return <UsageContent />;
      case 'users-management':
        return <UsersManagementContent />;
      case 'groups':
        return <GroupsContent organismId={undefined} />;
      case 'general':
      default:
        return <General />;
    }
  };

  return (
    <div className="mx-2 grid w-full max-w-6xl items-start md:grid-cols-[180px_1fr] lg:grid-cols-[250px_1fr]">
      <nav className="grid gap-4 text-sm text-muted-foreground">
        {user.roles.includes('SuperAdmin') && (
          <>
            <Link href="?section=general" className="hover:font-semibold">General</Link>
            <Link href="?section=new-session" className="hover:font-semibold">Nouvelle Session</Link>
            <Link href="?section=sessions" className="hover:font-semibold">Liste Sessions</Link>
            <Link href="?section=sessions-management" className="hover:font-semibold">Gestion Sessions</Link>
            <Link href="?section=templates" className="hover:font-semibold">Gestion des Templates</Link>
            <Link href="?section=users-management" className="hover:font-semibold">Gestion Utilisateurs</Link>
            <Link href="?section=groups" className="hover:font-semibold">Gestion des Groupes</Link>
            <Link href="?section=usage" className="hover:font-semibold">Consommation</Link>
            <Link href="?section=organizations" className="hover:font-semibold">Gestion des Organismes</Link>
            <Link href="?section=configuration-models" className="hover:font-semibold">Configuration des Modèles</Link>
            <Link href="?section=model-allocation" className="hover:font-semibold">Allocation des Modèles</Link>
            <Link href="?section=advanced" className="hover:font-semibold">Paramètres Avancés</Link>
          </>
        )}
        {user.roles.includes('Admin') && (
          <>
            <Link href="?section=general" className="hover:font-semibold">General</Link>
            <Link href="?section=new-session" className="hover:font-semibold">Nouvelle Session</Link>
            <Link href="?section=sessions" className="hover:font-semibold">Liste Sessions</Link>
            <Link href="?section=sessions-management-admin" className="hover:font-semibold">Gestion Sessions</Link>
            <Link href="?section=templates" className="hover:font-semibold">Gestion des Templates</Link>
            <Link href="?section=users-management" className="hover:font-semibold">Gestion Utilisateurs</Link>
            <Link href="?section=groups" className="hover:font-semibold">Gestion des Groupes</Link>
            <Link href="?section=usage" className="hover:font-semibold">Consommation</Link>
            <Link href="?section=support" className="hover:font-semibold">Support</Link>
            <Link href="?section=model-allocation" className="hover:font-semibold">Allocation des Modèles</Link>
            <Link href="?section=advanced" className="hover:font-semibold">Paramètres Avancés</Link>
          </>
        )}
        {user.roles.includes('Formateur') && (
          <>
            <Link href="?section=general" className="hover:font-semibold">General</Link>
            <Link href="?section=sessions-management-formateur" className="hover:font-semibold">Gestion Sessions</Link>
            <Link href="?section=sessions" className="hover:font-semibold">Toutes les Sessions</Link>
            <Link href="?section=users-management" className="hover:font-semibold">Gestion Utilisateurs</Link>
            <Link href="?section=groups" className="hover:font-semibold">Gestion des Groupes</Link>
            <Link href="?section=usage" className="hover:font-semibold">Consommation</Link>
            <Link href="?section=support" className="hover:font-semibold">Support</Link>
            <Link href="?section=advanced" className="hover:font-semibold">Paramètres Avancés</Link>
          </>
        )}
        {user.roles.includes('Formé') && (
          <>
            <Link href="?section=general" className="hover:font-semibold">General</Link>
            <Link href="?section=usage" className="hover:font-semibold">Consommation</Link>
            <Link href="?section=support" className="hover:font-semibold">Support</Link>
            <Link href="?section=advanced" className="hover:font-semibold">Advanced</Link>
          </>
        )}
      </nav>
      <div className="grid gap-6">
        {renderContent()}
      </div>
    </div>
  );
};

export default Dashboard;
