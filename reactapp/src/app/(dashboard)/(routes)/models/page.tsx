"use client";

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import withAuth from '@/src/hocs/withauth';
import Navbar from '@/components/navbar/navbar';
import { useUser } from '@/components/user/UserContext';
import ModelsConfig from '@/components/settings/dashboard/models-config';
import ModelAllocationSettings from '@/components/settings/dashboard/model-allocation';

const ModelsPageContent = () => {
  const router = useRouter();
  const { user: currentUser } = useUser();
  const [activeTab, setActiveTab] = useState<"configuration" | "allocation">("allocation");

  // Redirige les Formateurs vers le tableau de bord (permission insuffisante)
  useEffect(() => {
    if (currentUser && currentUser.roles?.includes('Formateur')) {
      router.push('/dashboard');
    }
  }, [currentUser, router]);

  if (!currentUser || !["SuperAdmin", "Admin"].includes(currentUser.roles?.[0])) {
    return null;
  }

  return (
    <div className="space-y-6">
      <div className="flex gap-2 border-b">
        {currentUser.roles?.includes("SuperAdmin") && (
          <button
            onClick={() => setActiveTab("configuration")}
            className={`px-4 py-2 font-semibold transition-colors ${
              activeTab === "configuration"
                ? "border-b-2 border-primary text-primary"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            Configuration des Modèles IA
          </button>
        )}
        <button
          onClick={() => setActiveTab("allocation")}
          className={`px-4 py-2 font-semibold transition-colors ${
            activeTab === "allocation"
              ? "border-b-2 border-primary text-primary"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          Allocation des Modèles IA
        </button>
      </div>

      <div>
        {activeTab === "configuration" && <ModelsConfig />}
        {activeTab === "allocation" && <ModelAllocationSettings />}
      </div>
    </div>
  );
};

const ModelsPage = () => {
  return (
    <div>
      <Navbar />
      <ModelsPageContent />
    </div>
  );
};

export default withAuth(ModelsPage);
