"use client";

import React, { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

const TokenVerifier = ({ children }: { children: React.ReactNode }) => {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [isReady, setIsReady] = useState(false);
  const [hasChecked, setHasChecked] = useState(false);

  useEffect(() => {
    // Try to get token from both searchParams (Next.js) and window.location (browser)
    let token = searchParams.get("session_token");

    // Fallback: if searchParams doesn't have it, try window.location.search
    if (!token && typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      token = params.get("session_token");
    }

    if (token) {
      setIsReady(true);
      setHasChecked(true);
    } else {
      // Mark as checked to avoid loops
      setHasChecked(true);
      // Use a delay to ensure searchParams are fully ready before redirecting
      const timer = setTimeout(() => {
        router.push("/sign-in");
      }, 200);
      return () => clearTimeout(timer);
    }
  }, [searchParams, router]);

  // Show loading state while checking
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
