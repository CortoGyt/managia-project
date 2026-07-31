"use client";

import React, { useState } from "react";
import withAuth from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";
import { useUser } from "@/components/user/UserContext";
import ActiveSessions from "@/components/settings/dashboard/fetchSessions";
import CreateSessionForm from "@/components/settings/dashboard/Inscription-Form";
import SuperAdminSessionsManagement from "@/components/settings/dashboard/SuperAdminSessionsManagement";
import AdminSessionsManagement from "@/components/settings/dashboard/AdminSessionsManagement";
import TemplatesManagement from "@/components/settings/dashboard/templates-management";

const SessionsPageContent = () => {
  const { user: currentUser } = useUser();
  const [activeTab, setActiveTab] = useState<"active" | "new" | "management" | "templates">("active");

  // Page-level guard: only SuperAdmin, Admin, Formateur can access
  if (!currentUser || !["SuperAdmin", "Admin", "Formateur"].includes(currentUser.roles?.[0])) {
    return null;
  }

  const isSuperAdmin = currentUser.roles?.includes("SuperAdmin");
  const isAdmin = currentUser.roles?.includes("Admin");
  const isFormateur = currentUser.roles?.includes("Formateur");

  return (
    <div className="space-y-6">
      {/* Tab Buttons */}
      <div className="flex gap-2 border-b flex-wrap">
        {/* Always visible: Sessions Actives */}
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

        {/* SuperAdmin or Admin only: Nouvelle Session */}
        {(isSuperAdmin || isAdmin) && (
          <button
            onClick={() => setActiveTab("new")}
            className={`px-4 py-2 font-semibold transition-colors ${
              activeTab === "new"
                ? "border-b-2 border-primary text-primary"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Nouvelle Session
          </button>
        )}

        {/* SuperAdmin or Admin only: Gestion des Sessions */}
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

        {/* SuperAdmin, Admin, or Formateur: Templates */}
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

      {/* Tab Content */}
      <div>
        {activeTab === "active" && <ActiveSessions />}
        {activeTab === "new" && <CreateSessionForm />}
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
