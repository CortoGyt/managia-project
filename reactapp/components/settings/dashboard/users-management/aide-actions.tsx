"use client";

import React from "react";
import { Edit2, KeyRound, Trash2 } from "lucide-react";

const AideActions: React.FC = () => (
  <div className="mb-4 p-4 rounded-lg border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20">
    <p className="text-sm font-semibold mb-2">Actions disponibles sur chaque utilisateur</p>
    <ul className="space-y-2 text-sm text-muted-foreground">
      <li className="flex items-start gap-2">
        <Edit2 className="w-4 h-4 text-blue-500 mt-0.5 flex-shrink-0" />
        <span>
          <span className="font-medium text-foreground">Modifier</span> : changer le rôle, le statut (actif ou
          inactif) et les groupes de l&apos;utilisateur. Le nom, le prénom et l&apos;organisme ne sont pas modifiables.
        </span>
      </li>
      <li className="flex items-start gap-2">
        <KeyRound className="w-4 h-4 text-amber-500 mt-0.5 flex-shrink-0" />
        <span>
          <span className="font-medium text-foreground">Lien de réinitialisation du mot de passe</span> : génère un
          lien pour que l&apos;utilisateur choisisse un nouveau mot de passe. Il lui est envoyé par mail ; si
          l&apos;envoi de mails est désactivé, le lien s&apos;affiche ici et vous le lui transmettez vous-même.
        </span>
      </li>
      <li className="flex items-start gap-2">
        <Trash2 className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
        <span>
          <span className="font-medium text-foreground">Supprimer</span> : supprime le compte de l&apos;utilisateur,
          après confirmation.
        </span>
      </li>
    </ul>
    <p className="text-xs text-muted-foreground mt-3">
      Vous ne pouvez ni réinitialiser le mot de passe ni supprimer votre propre compte. « Lecture seule » signifie
      que vous ne partagez aucun groupe avec cet utilisateur.
    </p>
  </div>
);

export default AideActions;
