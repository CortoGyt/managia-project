"use client";

import withAuth from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";
import UsageContent from "@/components/settings/dashboard/usage";

const UsagePage = () => {
  return (
    <>
      <Navbar />
      <UsageContent />
    </>
  );
};

export default withAuth(UsagePage);
