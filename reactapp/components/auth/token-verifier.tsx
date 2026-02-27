"use client";

import React, { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

const TokenVerifier = ({ children }: { children: React.ReactNode }) => {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isReady, setIsReady] = useState(false);

  useEffect(() => {
    const token = searchParams.get("session_token");

    // On ne redirige QUE si searchParams est stable ET que le token est vraiment absent
    if (token) {
      localStorage.setItem("session_token", token);
      setIsReady(true);
    } else {
      router.push("/sign-in");
    }
  }, [searchParams, router]);

  // Si on n'est pas prêt, on affiche un loader au lieu de rediriger ou d'afficher le form
  if (!isReady) {
    return (
      <div className="flex items-center justify-center h-screen text-white">
        Vérification du lien...
      </div>
    );
  }

  return <>{children}</>;
};

export default TokenVerifier;