"use client";

import React, { useState, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "@/components/ui/Card";
import { Empty } from "@/components/format/empty";
import { VideoResponse } from "@/types";
import { FetchVideosProps } from "@/types";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { Loader } from "lucide-react";

const FetchVideos: React.FC<FetchVideosProps> = ({ refreshKey }) => {
  const [videos, setVideos] = useState<VideoResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authFetch = useAuthFetch();
  const [hasPending, setHasPending] = useState(false);

  useEffect(() => {
    let isMounted = true;

    const fetchVideos = async () => {
      try {
        setIsLoading(true);
        console.log("Fetching videos... refreshKey:", refreshKey, "hasPending:", hasPending);
        // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
        const result = await authFetch<VideoResponse[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/videos/user-videos/`,
          { method: "GET" }
        );

        if (!result.success) {
          throw new Error(result.error || "Erreur serveur");
        }

        if (isMounted) {
          // result.data is already an array of VideoResponse
          const finalData = Array.isArray(result.data) ? result.data : [];
          console.log("Setting videos:", finalData.length, "videos");
          setVideos(finalData);
          
          // Vérifier s'il y a des vidéos en PENDING
          const pendingExists = finalData.some(video => video.video_url === "PENDING");
          setHasPending(pendingExists);
          console.log("Has pending videos:", pendingExists);
          
          setError(null);
        }
      } catch (e: any) {
        if (isMounted) {
          setError(e.message);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchVideos();

    return () => {
      isMounted = false;
    };
  }, [refreshKey, authFetch, hasPending]);

  // Auto-refresh quand il y a des vidéos PENDING
  useEffect(() => {
    if (!hasPending) return;
    
    console.log("Starting polling interval for PENDING videos...");
    const interval = setInterval(async () => {
      try {
        console.log("Polling for updated videos (PENDING)...");
        const result = await authFetch<VideoResponse[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/videos/user-videos/`,
          { method: "GET" }
        );

        if (result.success && Array.isArray(result.data)) {
          setVideos(result.data);
          
          const pendingExists = result.data.some(video => video.video_url === "PENDING");
          console.log("Polling result - Has pending:", pendingExists);
          
          if (!pendingExists) {
            setHasPending(false);
            console.log("No more PENDING videos, stopping polling");
          }
        }
      } catch (error) {
        console.error("Error polling videos:", error);
      }
    }, 2000); // Poll toutes les 2 secondes

    return () => {
      clearInterval(interval);
      console.log("Cleared polling interval");
    };
  }, [hasPending, authFetch]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-10">
        <p className="text-orange-500 animate-pulse font-bold">Chargement de vos vidéos...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-4 text-red-500 text-center">
        <p>Oups ! {error}</p>
      </div>
    );
  }

  if (videos.length === 0) {
    return <Empty label="Aucune vidéo trouvée dans votre historique." />;
  }

  return (
    <div className="w-full">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 p-4">
        {videos.map((video, index) => (
          <Card key={video.video_url || index} className="shadow-lg dark:text-black dark:bg-white overflow-hidden">
            <CardHeader className="p-4">
              <CardTitle className="text-sm font-medium line-clamp-2 text-center">
                {video.prompt}
              </CardTitle>
            </CardHeader>
            <CardContent className="flex justify-center p-2">
              {video.video_url && video.video_url !== "PENDING" ? (
                <video
                  src={video.video_url}
                  controls
                  className="rounded-md w-full aspect-video bg-black"
                  preload="metadata"
                />
              ) : (
                <div className="rounded-md w-full aspect-video bg-gray-200 dark:bg-gray-700 flex flex-col items-center justify-center gap-3">
                  <Loader className="animate-spin text-orange-500" size={32} />
                  <p className="text-sm text-gray-600 dark:text-gray-300">
                    Génération en cours...
                  </p>
                  {video.status && (
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      Statut: {video.status}
                    </p>
                  )}
                </div>
              )}
            </CardContent>
            <CardFooter className="flex justify-between p-2 text-xs text-gray-500">
               {/* Tu pourras ajouter ici la date ou le statut si besoin */}
               <span>Statut: {video.status || 'Prêt'}</span>
            </CardFooter>
          </Card>
        ))}
      </div>
    </div>
  );
};

export default FetchVideos;