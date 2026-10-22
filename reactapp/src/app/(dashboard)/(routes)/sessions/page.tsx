"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import withAuth from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";
import { useUser } from "@/components/user/UserContext";
import ActiveSessions from "@/components/settings/dashboard/fetchSessions";
import SuperAdminSessionsManagement from "@/components/settings/dashboard/SuperAdminSessionsManagement";
import AdminSessionsManagement from "@/components/settings/dashboard/AdminSessionsManagement";
import TemplatesManagement from "@/components/settings/dashboard/templates-management";

const SessionsPageContent = () => {
  const { user: currentUser } = useUser();
  const [activeTab, setActiveTab] = useState<"active" | "management" | "templates">("active");

  // Garde au niveau de la page : seuls SuperAdmin, Admin et Formateur y ont accès
  const routeur = useRouter();
  const roleAutorise = currentUser?.roles?.some((role: string) => ["SuperAdmin", "Admin", "Formateur"].includes(role));
  useEffect(() => {
    if (currentUser && !roleAutorise) routeur.replace("/dashboard");
  }, [currentUser, roleAutorise, routeur]);

  if (!currentUser || !roleAutorise) {
    return null;
  }

  const isSuperAdmin = currentUser.roles?.includes("SuperAdmin");
  const isAdmin = currentUser.roles?.includes("Admin");
  const isFormateur = currentUser.roles?.includes("Formateur");

  return (
    <div className="space-y-6">
      {/* Boutons d'onglets */}
      <div className="flex gap-2 border-b flex-wrap">
        {/* Toujours visible : Sessions Actives */}
        <button
          onClick={() => setActiveTab("active")}
          className={`px-4 py-2 font-semibold transition-colors ${
            activeTab === "active"
              ? "border-b-2 border-primary text-primary"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          Sessions Actives
        </button>

        {/* SuperAdmin ou Admin uniquement : Gestion des Sessions */}
        {(isSuperAdmin || isAdmin) && (
          <button
            onClick={() => setActiveTab("management")}
            className={`px-4 py-2 font-semibold transition-colors ${
              activeTab === "management"
                ? "border-b-2 border-primary text-primary"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Gestion des Sessions
          </button>
        )}

        {/* SuperAdmin, Admin ou Formateur : Templates */}
        {(isSuperAdmin || isAdmin || isFormateur) && (
          <button
            onClick={() => setActiveTab("templates")}
            className={`px-4 py-2 font-semibold transition-colors ${
              activeTab === "templates"
                ? "border-b-2 border-primary text-primary"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Templates
          </button>
        )}
      </div>

      {/* Contenu de l'onglet */}
      <div>
        {activeTab === "active" && <ActiveSessions />}
        {activeTab === "management" && (
          <>
            {isSuperAdmin && <SuperAdminSessionsManagement />}
            {isAdmin && !isSuperAdmin && <AdminSessionsManagement />}
          </>
        )}
        {activeTab === "templates" && <TemplatesManagement />}
      </div>
    </div>
  );
};

const SessionsPage = () => {
  return (
    <>
      <Navbar />
      <SessionsPageContent />
    </>
  );
};

export default withAuth(SessionsPage);
