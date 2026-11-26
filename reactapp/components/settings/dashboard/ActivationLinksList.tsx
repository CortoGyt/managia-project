"use client";

import React, { useState } from "react";
import { Copy, CheckCircle, Download } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { copierTexte } from "@/lib/copierTexte";

export interface ActivationLinkItem {
  email: string;
  nom?: string;
  prenom?: string;
  /** Chemin relatif renvoyé par l'API, ex. `/sign-up?session_token=...` */
  activation_path: string;
}

const MESSAGE_ECHEC_COPIE = "Copie impossible : téléchargez plutôt les liens dans le fichier CSV.";

interface ActivationLinksListProps {
  links: ActivationLinkItem[];
}

const construireLienComplet = (path: string): string => {
  const origin = typeof window !== "undefined" ? window.location.origin : "";
  return `${origin}${path}`;
};

/**
 * Liste des liens d'activation des formés créés par un import CSV.
 *
 * L'API ne renvoie ces liens que lorsque l'envoi de mail est désactivé (MAIL_ENABLED) :
 * personne ne les reçoit alors par mail. Chaque lien peut être copié, ou tous peuvent être
 * exportés dans un fichier CSV à transmettre aux formés.
 */
const ActivationLinksList: React.FC<ActivationLinksListProps> = ({ links }) => {
  const [copiedEmail, setCopiedEmail] = useState<string | null>(null);
  const [copiedAll, setCopiedAll] = useState(false);

  const gererCopieUnique = async (item: ActivationLinkItem) => {
    const ok = await copierTexte(construireLienComplet(item.activation_path));
    if (ok) {
      setCopiedEmail(item.email);
      setTimeout(() => setCopiedEmail(null), 2000);
    } else {
      toast.error(MESSAGE_ECHEC_COPIE);
    }
  };

  const gererCopieTout = async () => {
    const lines: string[] = [];
    for (const item of links) {
      lines.push(`${item.email} : ${construireLienComplet(item.activation_path)}`);
    }
    const ok = await copierTexte(lines.join("\n"));
    if (ok) {
      setCopiedAll(true);
      setTimeout(() => setCopiedAll(false), 2000);
    } else {
      toast.error(MESSAGE_ECHEC_COPIE);
    }
  };

  const gererTelechargement = () => {
    const lines: string[] = ["email,nom,prenom,lien_activation"];
    for (const item of links) {
      lines.push(`${item.email},${item.nom ?? ""},${item.prenom ?? ""},${construireLienComplet(item.activation_path)}`);
    }
    const blob = new Blob(["﻿" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "liens_activation.csv");
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  return (
    <Card className="p-4 text-left border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-900/20 space-y-3">
      <div>
        <h3 className="font-semibold text-amber-900 dark:text-amber-200">
          Liens d&apos;activation à transmettre ({links.length})
        </h3>
        <p className="text-sm text-amber-800 dark:text-amber-300">
          {"L'envoi d'emails est désactivé : transmettez à chaque formé son lien. Ils sont valables 24 heures et ne sont affichés qu'une seule fois."}
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button onClick={gererCopieTout} className="bg-amber-600 hover:bg-amber-700 text-white">
          {copiedAll ? <CheckCircle className="w-4 h-4 mr-2" /> : <Copy className="w-4 h-4 mr-2" />}
          {copiedAll ? "Copié" : "Copier tous les liens"}
        </Button>
        <Button onClick={gererTelechargement} variant="outline">
          <Download className="w-4 h-4 mr-2" /> Télécharger en CSV
        </Button>
      </div>

      <div className="border rounded-lg bg-white dark:bg-gray-800 overflow-y-auto max-h-[320px]">
        <table className="w-full text-sm text-left border-collapse">
          <thead className="bg-muted sticky top-0 border-b">
            <tr>
              <th className="p-2 font-bold text-muted-foreground">Formé</th>
              <th className="p-2 font-bold text-muted-foreground">Email</th>
              <th className="p-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {links.map((item) => (
              <tr key={item.email}>
                <td className="p-2 text-foreground">
                  <span className="font-semibold">{item.nom}</span> {item.prenom}
                </td>
                <td className="p-2 font-mono text-muted-foreground">{item.email}</td>
                <td className="p-2 text-right">
                  <Button size="sm" variant="outline" onClick={() => gererCopieUnique(item)}>
                    {copiedEmail === item.email ? <CheckCircle className="w-4 h-4 mr-1" /> : <Copy className="w-4 h-4 mr-1" />}
                    {copiedEmail === item.email ? "Copié" : "Copier le lien"}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
};

export default ActivationLinksList;
