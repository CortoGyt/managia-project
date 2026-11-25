"use client";


import { DocumentationContent } from "@/components/documentation/documentation-content";
import avecAuthentification from "@/src/hocs/withauth";
import Navbar from "@/components/navbar/navbar";



const DocumentationPage = () =>  {
  return (
      <div className={''}>
          <Navbar />
          <DocumentationContent />
      </div>
  );
}

export default avecAuthentification(DocumentationPage);
