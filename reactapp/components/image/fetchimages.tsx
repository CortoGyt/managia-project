"use client";

import React, { useState, useEffect } from "react";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "@/components/ui/Card";
import Image from "next/image";
import { Empty } from "@/components/format/empty";
import { ImageResponse } from "@/types";
import { FetchImagesProps } from "@/types";
import ImageDownloader from "@/components/image/imagedownloader";
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";

const FetchImages: React.FC<FetchImagesProps> = ({ refreshKey }) => {
  const [images, setImages] = useState<ImageResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hasMounted, setHasMounted] = useState(false);
  const authFetch = useAuthFetch();

  useEffect(() => {
    setHasMounted(true); // <--- On confirme qu'on est côté client
  }, []);

  useEffect(() => {
    if (!hasMounted) return
    let isMounted = true; // Track whether component is mounted
    
    console.log("Fetching images... refreshKey:", refreshKey);
    
    const fetchImages = async () => {
      try {
        // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
        const result = await authFetch<ImageResponse[]>(
          `${process.env.NEXT_PUBLIC_API_BASE_URL}/images/user-images/`,
          { method: "GET" }
        );

        console.log("Fetch result:", result);

        if (!result.success) {
          throw new Error(result.error || "Failed to fetch images");
        }

        if (isMounted) {  // Only set state if the component is still mounted
          console.log("Setting images:", result.data?.length || 0, "images");
          setImages(result.data || []);
        }
      } catch (e: any) {
        if (isMounted) {
          console.error("Error fetching images:", e);
          setError(e.message);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    fetchImages();

    return () => {
      isMounted = false; // Cleanup when component unmounts
    };
  }, [refreshKey, hasMounted, authFetch]);

  if (!hasMounted) return null;
  
  if (isLoading) {
    return <p>Loading...</p>;
  }

  if (error) {
    return <p>Error: {error}</p>;
  }

  if (images.length === 0) {
    return <Empty label="No images found" />;
  }
// eslint-disable-next-line @next/next/no-img-element
  return (
    <div className="flex m-4 p-4">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 ">
        {images.map((image) => (
          <Card key={image.image_url} className={"shadow-lg dark:text-black dark:bg-white"}>
            <CardHeader>
              <CardTitle className={'flex flex-col items-center'}>{image.prompt}</CardTitle>
            </CardHeader>
            <CardContent>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={image.image_url}
                alt={image.prompt}
                width={500}
                height={500}
                className="rounded-lg"
                loading="lazy"
              />
            </CardContent>
              <CardFooter className={'flex flex-col items-center'}>
                <div className={'w-full py-2 px-4 rounded-md bg-[#111827] text-white hover:bg-slate-800 transition-colors'}>
                  <ImageDownloader imageUrl={image.image_url} />
                </div>
              </CardFooter>
          </Card>
        ))}
      </div>
    </div>
  );
};

export default FetchImages;