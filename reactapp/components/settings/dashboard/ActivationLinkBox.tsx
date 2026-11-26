"use client";

import React, { useState } from "react";
import { Copy, CheckCircle, X } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { copierTexte } from "@/lib/copierTexte";

interface ActivationLinkBoxProps {
  /** Email de la personne qui doit utiliser le lien */
  email: string;
  /** Chemin relatif renvoyé par l'API (activation_path), ex. `/sign-up?session_token=...` */
  path: string;
  onClose: () => void;
}

/**
 * Affiche le lien d'activation / de réinitialisation à transmettre à un utilisateur.
 *
 * L'API ne renvoie ce lien que lorsque l'envoi de mail est désactivé (MAIL_ENABLED) : personne ne
 * le reçoit alors par mail. Le chemin relatif est préfixé avec l'origine du site courant.
 */
const ActivationLinkBox: React.FC<ActivationLinkBoxProps> = ({ email, path, onClose }) => {
  const [copied, setCopied] = useState(false);
  const fullLink = `${typeof window !== "undefined" ? window.location.origin : ""}${path}`;

  const gererCopie = async () => {
    const reussi = await copierTexte(fullLink);
    if (reussi) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
      return;
    }
    // Copie impossible : sélectionne le champ pour une copie manuelle (Ctrl+C) et prévient
    const field = document.getElementById("activation-link-field") as HTMLInputElement | null;
    field?.focus();
    field?.select();
    toast.error("Copie impossible : sélectionnez le lien puis faites Ctrl+C.");
  };

  return (
    <Card className="p-4 mb-6 border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-900/20">
      <div className="flex justify-between items-start gap-3 mb-2">
        <div>
          <h3 className="font-semibold text-amber-900 dark:text-amber-200">Lien d&apos;activation à transmettre</h3>
          <p className="text-sm text-amber-800 dark:text-amber-300">
            L&apos;envoi d&apos;emails est désactivé : transmettez ce lien à <strong>{email}</strong>. Il est valable 24 heures.
          </p>
        </div>
        <button onClick={onClose} className="p-1 hover:bg-amber-100 dark:hover:bg-amber-800/40 rounded" title="Fermer">
          <X className="w-5 h-5" />
        </button>
      </div>
      <div className="flex gap-2">
        <input
          id="activation-link-field"
          readOnly
          value={fullLink}
          onFocus={(e) => e.currentTarget.select()}
          className="flex-1 px-3 py-2 text-sm border rounded bg-white dark:bg-gray-800 dark:border-gray-600 dark:text-white"
        />
        <Button onClick={gererCopie} className="bg-amber-600 hover:bg-amber-700 text-white">
          {copied ? <CheckCircle className="w-4 h-4 mr-2" /> : <Copy className="w-4 h-4 mr-2" />}
          {copied ? "Copié" : "Copier le lien"}
        </Button>
      </div>
    </Card>
  );
};

export default ActivationLinkBox;
