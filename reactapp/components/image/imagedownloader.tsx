"use client";

import React, { useState } from "react";
import { Download, Loader2 } from "lucide-react";

interface ImageDownloaderProps {
    imageUrl: string;
}

const ImageDownloader: React.FC<ImageDownloaderProps> = ({ imageUrl }) => {
    const [isConverting, setIsConverting] = useState(false);

    const handleDownload = () => {
        setIsConverting(true);

        const img = new Image();
        img.crossOrigin = "anonymous"; // Très important pour ImgBB
        img.src = imageUrl;

        img.onload = () => {
            const canvas = document.createElement("canvas");
            canvas.width = img.width;
            canvas.height = img.height;

            const ctx = canvas.getContext("2d");
            if (ctx) {
                ctx.drawImage(img, 0, 0);
                
                // Conversion en PNG
                const pngUrl = canvas.toDataURL("image/png");

                // Création du lien de téléchargement temporaire
                const downloadLink = document.createElement("a");
                downloadLink.href = pngUrl;
                downloadLink.download = `managia-${Date.now()}.png`;
                document.body.appendChild(downloadLink);
                downloadLink.click();
                document.body.removeChild(downloadLink);
            }
            setIsConverting(false);
        };

        img.onerror = () => {
            console.error("Erreur de chargement de l'image pour conversion");
            setIsConverting(false);
            // Fallback : ouvrir dans un nouvel onglet si le canvas échoue
            window.open(imageUrl, '_blank');
        };
    };

    return (
        <button 
            onClick={handleDownload}
            disabled={isConverting}
            className="flex items-center justify-center gap-2 w-full h-full bg-transparent border-none text-current"
        >
            {isConverting ? (
                <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Conversion...</span>
                </>
            ) : (
                <>
                    <Download className="h-4 w-4" />
                    <span>Télécharger PNG</span>
                </>
            )}
        </button>
    );
};

export default ImageDownloader;