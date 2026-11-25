"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import avecAuthentification from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";
import Budgets from "@/components/settings/dashboard/budgets";
import { useUser } from "@/components/user/UserContext";
import { peutAcceder } from "@/lib/roles";

const BudgetsPage = () => {
  const routeur = useRouter();
  const { user } = useUser();
  const roleAutorise = peutAcceder(user?.roles, "/budgets");

  // Un rôle refusé est ramené à l'accueil (le backend refuse déjà les données)
  useEffect(() => {
    if (user && !roleAutorise) routeur.replace("/dashboard");
  }, [user, roleAutorise, routeur]);

  if (!user || !roleAutorise) {
    return null;
  }

  return (
    <>
      <Navbar />
      <div className="px-4 py-4 md:px-8 lg:px-16">
        <Budgets />
      </div>
    </>
  );
};

export default avecAuthentification(BudgetsPage);
