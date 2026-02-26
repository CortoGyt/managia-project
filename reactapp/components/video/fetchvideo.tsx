import React, { useState, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "@/components/ui/Card";
import { Empty } from "@/components/format/empty";
import { VideoResponse } from "@/types";
import { FetchVideosProps } from "@/types";

const FetchVideos: React.FC<FetchVideosProps> = ({ refreshKey }) => {
  const [videos, setVideos] = useState<VideoResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;

    const fetchVideos = async () => {
      const token = localStorage.getItem('token');
      
      if (!token) {
        setError("Session expirée. Veuillez vous reconnecter.");
        setIsLoading(false);
        return;
      }

      try {
        setIsLoading(true);
        const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/video/user-videos/`, {
          method: "GET",
          headers: {
            "Content-Type": "application/json",
            'Authorization': `Bearer ${token}`
          },
          credentials: "same-origin"
        });

        if (!response.ok) {
          throw new Error(`Erreur serveur (${response.status})`);
        }

        const data = await response.json();
        
        // --- LOG DE DEBUG ---
        // Regarde dans la console F12 ce qui s'affiche ici :
        console.log("Données reçues de l'API :", data);

        if (isMounted) {
          // Sécurité : Si l'API renvoie { videos: [...] } au lieu de [...]
          const finalData = Array.isArray(data) ? data : (data.videos || []);
          setVideos(finalData);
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
  }, [refreshKey]); // Se recharge automatiquement quand refreshKey change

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
              <video
                src={video.video_url}
                controls
                className="rounded-md w-full aspect-video bg-black"
                preload="metadata"
              />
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