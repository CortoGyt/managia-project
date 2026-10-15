"use client";

import withAuth from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";
import Budgets from "@/components/settings/dashboard/budgets";

const BudgetsPage = () => {
  return (
    <>
      <Navbar />
      <div className="px-4 py-4 md:px-8 lg:px-16">
        <Budgets />
      </div>
    </>
  );
};

export default withAuth(BudgetsPage);
