'use client';

import { useState, type ImgHTMLAttributes, type VideoHTMLAttributes } from 'react';

// Images et vidéos générées : seule l'adresse renvoyée par le fournisseur (EdenAI) est enregistrée. Si elle ne
// répond plus (lien expiré, fournisseur indisponible, ancienne donnée de test), on affiche un encadré clair au
// lieu de l'icône d'image cassée du navigateur.

function MediaIndisponible({ type, className }: { type: 'image' | 'vidéo'; className?: string }) {
  return (
    <div
      role="img"
      aria-label={`${type === 'image' ? 'Image' : 'Vidéo'} indisponible`}
      className={`flex min-h-32 items-center justify-center rounded-lg border border-dashed bg-muted p-6 text-center text-sm text-muted-foreground ${className ?? ''}`}
    >
      {type === 'image' ? 'Image indisponible' : 'Vidéo indisponible'} : le lien du fournisseur ne répond plus
      (il a peut-être expiré).
    </div>
  );
}

type ProprietesImage = ImgHTMLAttributes<HTMLImageElement> & { src: string };

export function ImageDistante({ src, alt = 'Image générée', className, ...autres }: ProprietesImage) {
  // Adresse en échec, pour revenir à l'image si l'adresse change
  const [srcEnEchec, setSrcEnEchec] = useState<string | null>(null);
  if (srcEnEchec === src) {
    return <MediaIndisponible type="image" className={className} />;
  }
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt} className={className} onError={() => setSrcEnEchec(src)} {...autres} />;
}

type ProprietesVideo = VideoHTMLAttributes<HTMLVideoElement> & { src: string };

export function VideoDistante({ src, className, ...autres }: ProprietesVideo) {
  const [srcEnEchec, setSrcEnEchec] = useState<string | null>(null);
  if (srcEnEchec === src) {
    return <MediaIndisponible type="vidéo" className={className} />;
  }
  return <video src={src} className={className} onError={() => setSrcEnEchec(src)} {...autres} />;
}
