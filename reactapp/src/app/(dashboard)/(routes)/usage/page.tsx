"use client";

import avecAuthentification from "@/src/hocs/withauth";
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

export default avecAuthentification(UsagePage);
