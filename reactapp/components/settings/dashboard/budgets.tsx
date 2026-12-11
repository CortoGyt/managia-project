"use client";

import React, { useState } from "react";
import { Wallet } from "lucide-react";
import { useUser } from "@/components/user/UserContext";
import { ReglagesGlobauxCard } from "./budgets/reglages-globaux";
import { TableauOrganismes } from "./budgets/tableau-organismes";
import { BudgetOrganismeAdmin } from "./budgets/budget-organisme-admin";

const Budgets: React.FC = () => {
  const { user } = useUser();
  const [rechargement, setRechargement] = useState(0);
  const estSuperAdmin = user?.roles?.includes("SuperAdmin");
  const estAdmin = user?.roles?.includes("Admin");

  return (
    <div className="grid gap-6">
      <div className="flex items-center gap-2">
        <Wallet className="h-5 w-5" />
        <h1 className="text-xl font-semibold">Budgets et tarifs</h1>
      </div>
      {estSuperAdmin && (
        <>
          <ReglagesGlobauxCard onSaved={() => setRechargement((precedent) => precedent + 1)} />
          <TableauOrganismes
            rechargement={rechargement}
            onSaved={() => setRechargement((precedent) => precedent + 1)}
          />
        </>
      )}
      {!estSuperAdmin && estAdmin && user?.organism_id && <BudgetOrganismeAdmin organismId={user.organism_id} />}
      {!estSuperAdmin && !estAdmin && <p className="text-sm text-muted-foreground">Accès réservé aux administrateurs.</p>}
    </div>
  );
};

export default Budgets;
