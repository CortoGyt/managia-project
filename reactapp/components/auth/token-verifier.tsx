"use client";

import React, { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

const TokenVerifier = ({ children }: { children: React.ReactNode }) => {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isReady, setIsReady] = useState(false);
  const [hasChecked, setHasChecked] = useState(false);

  useEffect(() => {
    // Tente de récupérer le jeton depuis searchParams (Next.js) puis window.location (navigateur)
    let token = searchParams.get("session_token");

    // Repli : si searchParams ne le contient pas, essaie window.location.search
    if (!token && typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      token = params.get("session_token");
    }

    if (token) {
      setIsReady(true);
      setHasChecked(true);
    } else {
      // Marque comme vérifié pour éviter les boucles
      setHasChecked(true);
      // Utilise un délai pour s'assurer que searchParams est prêt avant de rediriger
      const timer = setTimeout(() => {
        router.push("/sign-in");
      }, 200);
      return () => clearTimeout(timer);
    }
  }, [searchParams, router]);

  // Affiche l'état de chargement pendant la vérification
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
